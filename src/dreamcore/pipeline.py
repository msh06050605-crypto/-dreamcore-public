"""Main pipeline orchestrator with checkpoint/resume support."""

import json
import logging
import time
from dataclasses import dataclass, field, asdict
from pathlib import Path
from uuid import uuid4

from dreamcore.config import PipelineConfig, load_config
from dreamcore.editing.audio_composer import AudioComposer
from dreamcore.editing.editor import VideoEditor
from dreamcore.editing.video_looper import VideoLooper
from dreamcore.interfaces.music_generator import GeneratedTrack
from dreamcore.interfaces.video_generator import GeneratedClip
from dreamcore.music.placeholder_generator import PlaceholderMusicGenerator
from dreamcore.notifications.notifier import Notifier, NotifierConfig
from dreamcore.upload.auth import get_youtube_service
from dreamcore.upload.metadata import MetadataGenerator, VideoMetadata
from dreamcore.upload.youtube_uploader import YouTubeUploader
from dreamcore.utils.file_manager import FileManager
from dreamcore.utils.logger import setup_logger

logger = logging.getLogger("dreamcore")

STAGES = ["music", "video_clip", "thumbnail", "editing", "upload"]


@dataclass
class StageResult:
    status: str = "pending"  # pending | completed | failed | skipped
    started_at: str = ""
    completed_at: str = ""
    output_files: list[str] = field(default_factory=list)
    extra_data: dict = field(default_factory=dict)  # For storing metadata (tracks info, etc.)
    error: str = ""


@dataclass
class RunState:
    run_id: str = ""
    status: str = "pending"  # pending | in_progress | completed | failed
    current_stage: str = ""
    stages: dict[str, StageResult] = field(default_factory=dict)

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "RunState":
        data = json.loads(path.read_text(encoding="utf-8"))
        state = cls(
            run_id=data["run_id"],
            status=data["status"],
            current_stage=data["current_stage"],
        )
        for name, stage_data in data.get("stages", {}).items():
            state.stages[name] = StageResult(**stage_data)
        return state


class Pipeline:
    """Orchestrates the full video creation pipeline with checkpoint/resume."""

    def __init__(self, config: PipelineConfig):
        self._config = config
        self._file_mgr = FileManager(config.workspace_dir)
        self._notifier = Notifier(NotifierConfig(
            enabled=config.notifications.enabled,
            provider=config.notifications.provider,
            webhook_url=config.notification_webhook_url,
        ))

    def run(self, run_id: str | None = None, from_stage: str | None = None) -> str:
        """Run the full pipeline. Returns the YouTube video ID."""
        run_id = run_id or uuid4().hex[:8]
        run_dir = self._file_mgr.create_run_dir(run_id)
        state_path = run_dir / "run_state.json"

        # Load or create run state
        if state_path.exists() and from_stage is None:
            state = RunState.load(state_path)
            logger.info("Resuming run %s from last checkpoint.", run_id)
        else:
            state = RunState(run_id=run_id, status="in_progress")
            for stage in STAGES:
                state.stages[stage] = StageResult()

        # Skip to from_stage if specified
        skip_until = from_stage
        state.status = "in_progress"

        try:
            # Stage 1: Music generation
            tracks = self._run_stage(
                state, state_path, "music", skip_until,
                lambda: self._generate_music(run_dir),
            )

            # Stage 2: Video clip (manual or auto)
            clip = self._run_stage(
                state, state_path, "video_clip", skip_until,
                lambda: self._get_video_clip(run_dir),
            )

            # Stage 3: Thumbnail
            thumbnail_path = self._run_stage(
                state, state_path, "thumbnail", skip_until,
                lambda: self._generate_thumbnail(run_dir),
            )

            # Stage 4: Video editing
            output_path = self._run_stage(
                state, state_path, "editing", skip_until,
                lambda: self._edit_video(run_dir, tracks, clip),
            )

            # Stage 5: YouTube upload
            video_id = self._run_stage(
                state, state_path, "upload", skip_until,
                lambda: self._upload(output_path, thumbnail_path, tracks),
            )

            state.status = "completed"
            state.save(state_path)
            self._notifier.notify_upload_complete(video_id, f"Run {run_id}")
            logger.info("Pipeline complete! Video ID: %s", video_id)
            return video_id

        except Exception as e:
            state.status = "failed"
            state.save(state_path)
            self._notifier.alert_pipeline_error(state.current_stage, e)
            raise

    def _run_stage(self, state: RunState, state_path: Path, stage_name: str,
                   skip_until: str | None, fn) -> any:
        """Run a pipeline stage with checkpoint support."""
        stage = state.stages[stage_name]

        # Skip if already completed
        if stage.status == "completed" and skip_until is None:
            logger.info("Skipping completed stage: %s", stage_name)
            return self._load_stage_result(stage, stage_name)

        # Skip until we reach the target stage
        if skip_until and stage_name != skip_until:
            if stage.status == "completed":
                logger.info("Skipping stage: %s (jumping to %s)", stage_name, skip_until)
                return self._load_stage_result(stage, stage_name)

        state.current_stage = stage_name
        stage.status = "in_progress"
        stage.started_at = time.strftime("%Y-%m-%d %H:%M:%S")
        state.save(state_path)

        logger.info("=== Stage: %s ===", stage_name)
        result = fn()

        stage.status = "completed"
        stage.completed_at = time.strftime("%Y-%m-%d %H:%M:%S")
        if isinstance(result, Path):
            stage.output_files = [str(result)]
        elif isinstance(result, list) and result and isinstance(result[0], GeneratedTrack):
            stage.output_files = [str(t.file_path) for t in result]
            stage.extra_data = {
                "tracks": [
                    {"title": t.title, "file_path": str(t.file_path),
                     "duration_seconds": t.duration_seconds, "metadata": t.metadata}
                    for t in result
                ]
            }
        elif isinstance(result, GeneratedClip):
            stage.output_files = [str(result.file_path)]
            stage.extra_data = {
                "duration_seconds": result.duration_seconds,
                "resolution": list(result.resolution),
            }
        elif isinstance(result, str):
            stage.output_files = [result]
        state.save(state_path)

        return result

    def _load_stage_result(self, stage: StageResult, stage_name: str = ""):
        """Load result from a completed stage's checkpoint data."""
        # Restore GeneratedTrack list
        if "tracks" in stage.extra_data:
            return [
                GeneratedTrack(
                    title=t["title"],
                    file_path=Path(t["file_path"]),
                    duration_seconds=t["duration_seconds"],
                    metadata=t.get("metadata", {}),
                )
                for t in stage.extra_data["tracks"]
            ]

        # Restore GeneratedClip
        if "duration_seconds" in stage.extra_data and "resolution" in stage.extra_data:
            return GeneratedClip(
                file_path=Path(stage.output_files[0]),
                duration_seconds=stage.extra_data["duration_seconds"],
                resolution=tuple(stage.extra_data["resolution"]),
            )

        # Default: return Path or string
        if stage.output_files:
            if len(stage.output_files) == 1:
                return Path(stage.output_files[0])
            return [Path(f) for f in stage.output_files]
        return None

    # --- Stage implementations ---

    def _generate_music(self, run_dir: Path) -> list[GeneratedTrack]:
        music_dir = self._file_mgr.get_music_dir(run_dir)
        generator = PlaceholderMusicGenerator(output_dir=music_dir)
        try:
            tracks = generator.generate(
                prompt=self._config.music.genre_prompt,
                count=self._config.music.tracks_per_video,
            )
        finally:
            generator.close()

        if not tracks:
            raise RuntimeError("No music tracks were generated.")
        return tracks

    def _get_video_clip(self, run_dir: Path) -> GeneratedClip:
        clips_dir = Path(self._config.video.fallback_clips_dir)
        if self._config.video.provider == "manual":
            from dreamcore.video.manual_provider import ManualVideoProvider
            provider = ManualVideoProvider(clips_dir)
            return provider.generate(
                prompt=self._config.video.prompt,
                resolution=self._config.video.resolution,
            )
        else:
            raise RuntimeError(f"Video provider '{self._config.video.provider}' not yet implemented.")

    def _generate_thumbnail(self, run_dir: Path) -> Path:
        thumb_dir = self._file_mgr.get_thumbnails_dir(run_dir)
        if self._config.thumbnail.provider == "gemini":
            from dreamcore.thumbnail.gemini_generator import GeminiThumbnailGenerator
            generator = GeminiThumbnailGenerator(
                api_key=self._config.gemini_api_key,
                output_dir=thumb_dir,
            )
            import random
            theme = random.choice(self._config.thumbnail.themes)
            prompt = self._config.thumbnail.prompt_template.format(theme=theme)
            result = generator.generate(prompt=prompt, resolution=self._config.thumbnail.resolution)
            return result.file_path
        else:
            raise RuntimeError(f"Thumbnail provider '{self._config.thumbnail.provider}' not yet implemented.")

    def _edit_video(self, run_dir: Path, tracks: list[GeneratedTrack],
                    clip: GeneratedClip) -> Path:
        cfg = self._config.editing
        composer = AudioComposer(
            crossfade_seconds=cfg.audio_crossfade_seconds,
            fade_in_seconds=cfg.audio_fade_in_seconds,
            fade_out_seconds=cfg.audio_fade_out_seconds,
            audio_codec=cfg.audio_codec,
            audio_bitrate=cfg.audio_bitrate,
        )
        looper = VideoLooper(
            crossfade_seconds=cfg.crossfade_duration_seconds,
            output_resolution=cfg.output_resolution,
            video_codec=cfg.video_codec,
            crf=cfg.crf,
            preset=cfg.preset,
        )
        editor = VideoEditor(composer, looper)
        output_path = self._file_mgr.get_output_dir(run_dir) / f"dreamcore_{time.strftime('%Y%m%d_%H%M%S')}.mp4"
        return editor.compose(tracks, clip, output_path)

    def _upload(self, video_path: Path, thumbnail_path: Path | None,
                tracks: list[GeneratedTrack]) -> str:
        cfg = self._config.upload
        service = get_youtube_service(
            client_id=self._config.google_client_id,
            client_secret=self._config.google_client_secret,
        )
        uploader = YouTubeUploader(service)

        # Generate metadata
        total_duration = sum(t.duration_seconds for t in tracks)
        meta_gen = MetadataGenerator(
            templates_dir=Path("templates"),
            default_tags=cfg.tags,
            title_pattern=cfg.title_pattern,
            ai_disclosure=cfg.ai_disclosure,
        )
        metadata = meta_gen.generate(
            tracks=tracks,
            video_duration_seconds=total_duration,
            category_id=cfg.default_category_id,
            privacy=cfg.default_privacy,
        )

        return uploader.upload(video_path, thumbnail_path, metadata)


def run_pipeline(config_path: str = "config.yaml", run_id: str | None = None,
                 from_stage: str | None = None) -> str:
    """Convenience function to run the pipeline."""
    config = load_config(Path(config_path))
    setup_logger(level=config.log_level, log_dir=config.workspace_dir / "logs")
    pipeline = Pipeline(config)
    return pipeline.run(run_id=run_id, from_stage=from_stage)

"""Final video editor — combines looped video with composed audio."""

import logging
import shutil
import subprocess
from pathlib import Path

from dreamcore.editing.audio_composer import AudioComposer
from dreamcore.editing.video_looper import VideoLooper
from dreamcore.interfaces.music_generator import GeneratedTrack
from dreamcore.interfaces.video_generator import GeneratedClip

logger = logging.getLogger("dreamcore")


class VideoEditor:
    """Orchestrates the full video editing pipeline: audio merge + video loop + final mux."""

    def __init__(self, audio_composer: AudioComposer, video_looper: VideoLooper):
        self._audio = audio_composer
        self._video = video_looper

    def compose(
        self,
        tracks: list[GeneratedTrack],
        clip: GeneratedClip,
        output_path: Path,
    ) -> Path:
        """Create the final video by composing audio and looping video.

        Steps:
          1. Merge audio tracks into a single playlist
          2. Loop video clip to match audio duration
          3. Mux audio + video into final output
        """
        if not tracks:
            raise ValueError("No audio tracks provided")

        output_path.parent.mkdir(parents=True, exist_ok=True)
        work_dir = output_path.parent

        # Pre-flight: check disk space (rough estimate: 2GB per hour of 1080p)
        total_audio_seconds = sum(t.duration_seconds for t in tracks)
        estimated_gb = max(2.0, total_audio_seconds / 3600 * 3)  # 3GB per hour with temp files
        free_gb = shutil.disk_usage(work_dir).free / (1024 ** 3)
        if free_gb < estimated_gb:
            raise RuntimeError(
                f"Insufficient disk space: ~{estimated_gb:.1f}GB needed, {free_gb:.1f}GB available"
            )

        # Step 1: Compose audio
        audio_path = work_dir / "_composed_audio.m4a"
        video_path = work_dir / "_looped_video.mp4"

        try:
            track_paths = [t.file_path for t in tracks]
            logger.info("Composing %d audio tracks...", len(track_paths))
            self._audio.compose(track_paths, audio_path)

            audio_duration = self._probe_duration(audio_path)
            logger.info("Audio playlist duration: %.1f seconds (%.1f minutes)", audio_duration, audio_duration / 60)

            # Step 2: Loop video
            logger.info("Creating video loop for %.1f seconds...", audio_duration)
            self._video.create_loop(clip.file_path, audio_duration, video_path)

            # Step 3: Final mux
            logger.info("Muxing audio + video into final output...")
            self._mux(video_path, audio_path, output_path)
        finally:
            # Cleanup temp files even on failure
            audio_path.unlink(missing_ok=True)
            video_path.unlink(missing_ok=True)

        logger.info("Final video created: %s (%.1f MB)", output_path, output_path.stat().st_size / (1024 * 1024))
        return output_path

    @staticmethod
    def _mux(video_path: Path, audio_path: Path, output_path: Path) -> None:
        """Mux video and audio streams into a single file."""
        cmd = [
            "ffmpeg", "-y",
            "-i", str(video_path),
            "-i", str(audio_path),
            "-c:v", "copy",  # No re-encoding of video
            "-c:a", "copy",  # No re-encoding of audio
            "-map", "0:v:0",
            "-map", "1:a:0",
            "-shortest",
            "-movflags", "+faststart",
            str(output_path),
        ]
        logger.debug("FFmpeg mux command: %s", " ".join(cmd))
        result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
        if result.returncode != 0:
            logger.error("FFmpeg mux stderr: %s", result.stderr[-2000:] if result.stderr else "")
            raise RuntimeError(f"FFmpeg mux failed with exit code {result.returncode}")

    @staticmethod
    def _probe_duration(path: Path) -> float:
        """Get media duration in seconds using ffprobe."""
        import json
        cmd = [
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_entries", "format=duration",
            str(path),
        ]
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True)
            data = json.loads(result.stdout)
            return float(data["format"]["duration"])
        except (subprocess.CalledProcessError, KeyError, ValueError, json.JSONDecodeError) as e:
            raise RuntimeError(f"Failed to probe duration of {path}: {e}") from e

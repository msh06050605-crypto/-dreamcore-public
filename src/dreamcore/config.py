from dataclasses import dataclass, field
from pathlib import Path

import yaml
from dotenv import load_dotenv
import os


@dataclass(frozen=True)
class MusicConfig:
    provider: str
    tracks_per_video: int
    target_duration_seconds: int
    genre_prompt: str
    style_tags: list[str]


@dataclass(frozen=True)
class VideoConfig:
    provider: str
    clip_duration_seconds: int
    resolution: tuple[int, int]
    prompt: str
    fallback_clips_dir: str


@dataclass(frozen=True)
class ThumbnailConfig:
    provider: str
    resolution: tuple[int, int]
    prompt_template: str
    themes: list[str]


@dataclass(frozen=True)
class EditingConfig:
    output_resolution: tuple[int, int]
    crossfade_duration_seconds: float
    target_video_duration_minutes: int
    max_video_duration_hours: int
    audio_fade_in_seconds: float
    audio_fade_out_seconds: float
    audio_crossfade_seconds: float
    video_codec: str
    audio_codec: str
    video_bitrate: str
    audio_bitrate: str
    crf: int
    preset: str


@dataclass(frozen=True)
class UploadConfig:
    default_category_id: str
    default_privacy: str
    default_language: str
    ai_disclosure: bool
    title_pattern: str
    tags: list[str]
    videos_per_month: int


@dataclass(frozen=True)
class NotificationConfig:
    enabled: bool
    on_error: bool
    on_auth_expiry: bool
    on_upload_complete: bool
    provider: str


@dataclass(frozen=True)
class PipelineConfig:
    # Secrets from .env
    music_api_base_url: str | None
    music_api_key: str | None
    gemini_api_key: str
    google_client_id: str
    google_client_secret: str
    youtube_channel_id: str
    notification_webhook_url: str | None

    # Settings from config.yaml
    music: MusicConfig
    video: VideoConfig
    thumbnail: ThumbnailConfig
    editing: EditingConfig
    upload: UploadConfig
    notifications: NotificationConfig
    workspace_dir: Path
    log_level: str
    max_retries: int
    retry_delay_seconds: float


def _get_env(key: str, required: bool = True) -> str | None:
    value = os.getenv(key)
    if value:
        value = value.strip()
    if required and not value:
        raise ValueError(f"Missing required environment variable: {key}")
    return value or None


def _parse_resolution(data: list, field_name: str) -> tuple[int, int]:
    if not isinstance(data, list) or len(data) != 2:
        raise ValueError(f"Invalid resolution for {field_name}: expected [width, height], got {data}")
    return (int(data[0]), int(data[1]))


def _safe_strip(value: str | None, field_name: str) -> str:
    if not value or not isinstance(value, str):
        raise ValueError(f"Missing or invalid string value for {field_name}")
    return value.strip()


def load_config(config_path: Path = Path("config.yaml"), env_path: Path = Path(".env")) -> PipelineConfig:
    load_dotenv(env_path)

    with open(config_path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)

    if not isinstance(cfg, dict):
        raise ValueError(f"Invalid config file: {config_path}")

    required_sections = ["pipeline", "music", "video", "thumbnail", "editing", "upload", "notifications"]
    for section in required_sections:
        if section not in cfg:
            raise ValueError(f"Missing required config section: {section}")

    pipeline = cfg["pipeline"]
    music = cfg["music"]
    video = cfg["video"]
    thumbnail = cfg["thumbnail"]
    editing = cfg["editing"]
    upload = cfg["upload"]
    notifications = cfg["notifications"]

    return PipelineConfig(
        music_api_base_url=_get_env("MUSIC_API_BASE_URL", required=False),
        music_api_key=_get_env("MUSIC_API_KEY", required=False),
        gemini_api_key=_get_env("GEMINI_API_KEY"),  # type: ignore[arg-type]
        google_client_id=_get_env("GOOGLE_CLIENT_ID"),  # type: ignore[arg-type]
        google_client_secret=_get_env("GOOGLE_CLIENT_SECRET"),  # type: ignore[arg-type]
        youtube_channel_id=_get_env("YOUTUBE_CHANNEL_ID"),  # type: ignore[arg-type]
        notification_webhook_url=_get_env("NOTIFICATION_WEBHOOK_URL", required=False),
        music=MusicConfig(
            provider=music["provider"],
            tracks_per_video=music["tracks_per_video"],
            target_duration_seconds=music["target_duration_seconds"],
            genre_prompt=_safe_strip(music.get("genre_prompt"), "music.genre_prompt"),
            style_tags=music.get("style_tags", []),
        ),
        video=VideoConfig(
            provider=video["provider"],
            clip_duration_seconds=video["clip_duration_seconds"],
            resolution=_parse_resolution(video["resolution"], "video.resolution"),
            prompt=_safe_strip(video.get("prompt"), "video.prompt"),
            fallback_clips_dir=video.get("fallback_clips_dir", "./workspace/video_clips/manual"),
        ),
        thumbnail=ThumbnailConfig(
            provider=thumbnail["provider"],
            resolution=_parse_resolution(thumbnail["resolution"], "thumbnail.resolution"),
            prompt_template=_safe_strip(thumbnail.get("prompt_template"), "thumbnail.prompt_template"),
            themes=thumbnail.get("themes", []),
        ),
        editing=EditingConfig(
            output_resolution=_parse_resolution(editing["output_resolution"], "editing.output_resolution"),
            crossfade_duration_seconds=float(editing["crossfade_duration_seconds"]),
            target_video_duration_minutes=int(editing["target_video_duration_minutes"]),
            max_video_duration_hours=int(editing["max_video_duration_hours"]),
            audio_fade_in_seconds=float(editing["audio_fade_in_seconds"]),
            audio_fade_out_seconds=float(editing["audio_fade_out_seconds"]),
            audio_crossfade_seconds=float(editing["audio_crossfade_seconds"]),
            video_codec=editing["video_codec"],
            audio_codec=editing["audio_codec"],
            video_bitrate=editing["video_bitrate"],
            audio_bitrate=editing["audio_bitrate"],
            crf=int(editing["crf"]),
            preset=editing["preset"],
        ),
        upload=UploadConfig(
            default_category_id=str(upload["default_category_id"]),
            default_privacy=upload["default_privacy"],
            default_language=upload["default_language"],
            ai_disclosure=bool(upload["ai_disclosure"]),
            title_pattern=upload["title_pattern"],
            tags=upload.get("tags", []),
            videos_per_month=int(upload.get("schedule", {}).get("videos_per_month", 10)),
        ),
        notifications=NotificationConfig(
            enabled=bool(notifications.get("enabled", True)),
            on_error=bool(notifications.get("on_error", True)),
            on_auth_expiry=bool(notifications.get("on_auth_expiry", True)),
            on_upload_complete=bool(notifications.get("on_upload_complete", True)),
            provider=notifications.get("provider", "console"),
        ),
        workspace_dir=Path(pipeline.get("workspace_dir", "./workspace")),
        log_level=pipeline.get("log_level", "INFO"),
        max_retries=int(pipeline.get("max_retries", 3)),
        retry_delay_seconds=float(pipeline.get("retry_delay_seconds", 30)),
    )

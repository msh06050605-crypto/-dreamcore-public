"""CLI interface for the DREAMCORE pipeline."""

import argparse
import sys
import logging
from pathlib import Path

from dreamcore.config import load_config
from dreamcore.utils.logger import setup_logger

logger = logging.getLogger("dreamcore")


def main():
    parser = argparse.ArgumentParser(
        prog="dreamcore",
        description="DREAMCORE — YouTube dreamcore ambient music automation pipeline",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Run command
    run_parser = subparsers.add_parser("run", help="Run the full pipeline")
    run_parser.add_argument("--count", type=int, default=1, help="Number of videos to generate")
    run_parser.add_argument("--resume", type=str, default=None, help="Resume a failed run by ID")
    run_parser.add_argument("--from-stage", type=str, default=None,
                            choices=["music", "video_clip", "thumbnail", "editing", "upload"],
                            help="Start from a specific stage")
    run_parser.add_argument("--config", type=str, default="config.yaml", help="Config file path")

    # Health check command
    subparsers.add_parser("health", help="Check all service credentials")

    # Config display command
    subparsers.add_parser("config", help="Display current configuration (secrets redacted)")

    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    if args.command == "run":
        _cmd_run(args)
    elif args.command == "health":
        _cmd_health()
    elif args.command == "config":
        _cmd_config()


def _load_config_safe(config_path: str = "config.yaml"):
    """Load config with user-friendly error handling."""
    try:
        return load_config(Path(config_path))
    except FileNotFoundError:
        logger.error("Config file not found: %s", config_path)
        logger.error("Copy .env.example to .env and fill in your credentials.")
        sys.exit(1)
    except ValueError as e:
        logger.error("Configuration error: %s", e)
        sys.exit(1)
    except Exception as e:
        logger.error("Failed to load config: %s", e)
        sys.exit(1)


def _cmd_run(args):
    """Run the pipeline."""
    from dreamcore.pipeline import Pipeline

    config = _load_config_safe(args.config)
    setup_logger(level=config.log_level, log_dir=config.workspace_dir / "logs")

    pipeline = Pipeline(config)
    failed_count = 0

    for i in range(args.count):
        if args.count > 1:
            logger.info("=== Video %d/%d ===", i + 1, args.count)

        try:
            run_id = args.resume if (args.resume and i == 0) else None
            video_id = pipeline.run(run_id=run_id, from_stage=args.from_stage)
            logger.info("Video %d complete: https://youtu.be/%s", i + 1, video_id)
        except Exception as e:
            logger.error("Video %d failed: %s", i + 1, e)
            failed_count += 1
            if args.count == 1:
                sys.exit(1)
            logger.info("Continuing with next video...")

    if failed_count > 0:
        logger.error("%d/%d videos failed.", failed_count, args.count)
        sys.exit(1)
    logger.info("All %d videos completed successfully.", args.count)


def _cmd_health():
    """Check all service credentials."""
    config = _load_config_safe()
    setup_logger(level="INFO")

    checks = []

    # Music provider check
    try:
        from dreamcore.music.placeholder_generator import PlaceholderMusicGenerator
        gen = PlaceholderMusicGenerator(config.workspace_dir / "music")
        ok = gen.health_check()
        gen.close()
        checks.append(("Music provider", ok, "Placeholder — implement your own MusicGenerator"))
    except Exception as e:
        checks.append(("Music provider", False, str(e)))

    # Gemini check
    try:
        from google import genai
        client = genai.Client(api_key=config.gemini_api_key)
        checks.append(("Gemini API", True, ""))
    except Exception as e:
        checks.append(("Gemini API", False, str(e)))

    # YouTube check
    try:
        from dreamcore.upload.auth import get_youtube_service
        from dreamcore.upload.youtube_uploader import YouTubeUploader
        service = get_youtube_service(config.google_client_id, config.google_client_secret)
        uploader = YouTubeUploader(service)
        ok = uploader.check_quota()
        checks.append(("YouTube API", ok, ""))
    except Exception as e:
        checks.append(("YouTube API", False, str(e)))

    # FFmpeg check
    try:
        import subprocess
        result = subprocess.run(["ffmpeg", "-version"], capture_output=True, text=True)
        checks.append(("FFmpeg", result.returncode == 0, ""))
    except Exception as e:
        checks.append(("FFmpeg", False, str(e)))

    # Print results
    print("\n=== DREAMCORE Health Check ===\n")
    all_ok = True
    for name, ok, error in checks:
        status = "OK" if ok else "FAIL"
        print(f"  [{status}] {name}" + (f" — {error}" if error else ""))
        if not ok:
            all_ok = False

    print()
    if all_ok:
        print("All services healthy.")
    else:
        print("Some services failed. Check configuration.")
        sys.exit(1)


def _cmd_config():
    """Display current config with secrets redacted."""
    config = _load_config_safe()

    def redact(s: str | None) -> str:
        if not s:
            return "(not set)"
        return s[:4] + "..." + s[-4:] if len(s) > 8 else "****"

    print("\n=== DREAMCORE Configuration ===\n")
    print(f"  Music API URL:   {config.music_api_base_url or '(not set)'}")
    print(f"  Music API Key:   {redact(config.music_api_key)}")
    print(f"  Gemini API Key:  {redact(config.gemini_api_key)}")
    print(f"  YouTube Client:  {redact(config.google_client_id)}")
    print(f"  Music Provider:  {config.music.provider}")
    print(f"  Video Provider:  {config.video.provider}")
    print(f"  Thumb Provider:  {config.thumbnail.provider}")
    print(f"  Tracks/Video:    {config.music.tracks_per_video}")
    print(f"  Output Res:      {config.editing.output_resolution}")
    print(f"  Upload Privacy:  {config.upload.default_privacy}")
    print(f"  Videos/Month:    {config.upload.videos_per_month}")
    print()

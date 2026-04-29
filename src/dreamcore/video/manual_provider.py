"""Manual video provider — picks a clip from a local directory."""

import json
import logging
import random
import subprocess
from pathlib import Path

from dreamcore.interfaces.video_generator import GeneratedClip

logger = logging.getLogger("dreamcore")


class ManualVideoProvider:
    """Picks a random video clip from a designated directory.

    Usage: manually download/generate clips and place them in the clips directory.
    The provider will randomly select one for each video.
    """

    SUPPORTED_EXTENSIONS = {".mp4", ".mov", ".avi", ".mkv", ".webm"}

    def __init__(self, clips_dir: Path):
        self._clips_dir = clips_dir
        self._clips_dir.mkdir(parents=True, exist_ok=True)

    def generate(
        self,
        prompt: str = "",
        duration_seconds: int = 10,
        resolution: tuple[int, int] = (1280, 720),
    ) -> GeneratedClip:
        """Select a random clip from the directory.

        Note: prompt, duration_seconds, resolution are accepted for Protocol
        compatibility but not used for selection.
        """
        clips = [
            f for f in self._clips_dir.iterdir()
            if f.is_file() and f.suffix.lower() in self.SUPPORTED_EXTENSIONS
        ]

        if not clips:
            raise FileNotFoundError(
                f"No video clips found in {self._clips_dir}. "
                f"Please add .mp4/.mov/.avi/.mkv/.webm files to this directory."
            )

        chosen = random.choice(clips)
        info = self._probe(chosen)
        logger.info("Selected video clip: %s (%.1fs, %dx%d)", chosen.name,
                     info["duration"], info["width"], info["height"])

        return GeneratedClip(
            file_path=chosen,
            duration_seconds=info["duration"],
            resolution=(info["width"], info["height"]),
        )

    def health_check(self) -> bool:
        """Check if clips directory exists and has at least one clip."""
        clips = [
            f for f in self._clips_dir.iterdir()
            if f.is_file() and f.suffix.lower() in self.SUPPORTED_EXTENSIONS
        ] if self._clips_dir.exists() else []

        if clips:
            logger.info("Manual provider: %d clips available in %s", len(clips), self._clips_dir)
            return True
        else:
            logger.warning("Manual provider: no clips in %s", self._clips_dir)
            return False

    @staticmethod
    def _probe(path: Path) -> dict:
        """Get video duration and resolution using ffprobe."""
        cmd = [
            "ffprobe", "-v", "quiet",
            "-print_format", "json",
            "-show_entries", "format=duration",
            "-show_entries", "stream=width,height",
            "-select_streams", "v:0",
            str(path),
        ]
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", check=True,
            )
            data = json.loads(result.stdout)
            duration = float(data.get("format", {}).get("duration", 0))
            streams = data.get("streams", [{}])
            width = int(streams[0].get("width", 0)) if streams else 0
            height = int(streams[0].get("height", 0)) if streams else 0
            return {"duration": duration, "width": width, "height": height}
        except (subprocess.CalledProcessError, KeyError, ValueError, json.JSONDecodeError) as e:
            raise RuntimeError(
                f"Invalid or corrupt video file: {path}. "
                f"Please ensure the file is a valid video. Error: {e}"
            ) from e

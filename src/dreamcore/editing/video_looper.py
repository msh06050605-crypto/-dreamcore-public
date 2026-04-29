"""Create seamless looping video from a short clip using FFmpeg."""

import json
import logging
import math
import subprocess
from pathlib import Path

logger = logging.getLogger("dreamcore")


class VideoLooper:
    """Creates seamless looping video using ping-pong (forward + reverse) technique."""

    def __init__(self, crossfade_seconds: float = 2.0,
                 output_resolution: tuple[int, int] = (1920, 1080),
                 video_codec: str = "libx264", crf: int = 23,
                 preset: str = "medium", video_bitrate: str = "4000k"):
        self._crossfade = crossfade_seconds
        self._resolution = output_resolution
        self._codec = video_codec
        self._crf = crf
        self._preset = preset
        self._bitrate = video_bitrate

    def create_loop(self, clip_path: Path, target_duration_seconds: float,
                    output_path: Path) -> Path:
        """Create a seamless looping video from a short clip.

        Strategy: ping-pong (original + reverse) for natural seamless loops.
        Steps:
          1. Create reversed copy
          2. Concatenate original + reversed = one seamless ping-pong cycle
          3. Loop the ping-pong cycle to fill target duration
          4. Scale to output resolution
        """
        output_path.parent.mkdir(parents=True, exist_ok=True)
        work_dir = output_path.parent

        clip_duration = self._probe_duration(clip_path)
        if clip_duration <= 0:
            raise ValueError(f"Invalid clip duration: {clip_duration}")

        # Step 1+2: Create ping-pong in a single FFmpeg command
        from uuid import uuid4
        pingpong_path = work_dir / f"_pingpong_{uuid4().hex[:8]}.mp4"
        self._create_pingpong(clip_path, pingpong_path)

        pingpong_duration = clip_duration * 2
        loop_count = math.ceil(target_duration_seconds / pingpong_duration)

        # Step 3+4: Loop and scale
        self._loop_and_scale(pingpong_path, loop_count, target_duration_seconds, output_path)

        # Cleanup temp file
        pingpong_path.unlink(missing_ok=True)

        logger.info(
            "Video loop created: %.1fs from %.1fs clip (%dx%d)",
            target_duration_seconds, clip_duration,
            self._resolution[0], self._resolution[1],
        )
        return output_path

    def _create_pingpong(self, clip_path: Path, output_path: Path) -> None:
        """Create a ping-pong (forward + reverse) video in one FFmpeg pass."""
        cmd = [
            "ffmpeg", "-y",
            "-i", str(clip_path),
            "-filter_complex",
            "[0:v]split[fwd][rev];[rev]reverse[reversed];[fwd][reversed]concat=n=2:v=1:a=0[out]",
            "-map", "[out]",
            "-an",  # No audio
            "-c:v", self._codec, "-crf", str(self._crf), "-preset", "fast",
            str(output_path),
        ]
        self._run_ffmpeg(cmd)

    def _loop_and_scale(self, pingpong_path: Path, loop_count: int,
                        target_duration: float, output_path: Path) -> None:
        """Loop the ping-pong clip and scale to output resolution."""
        w, h = self._resolution
        cmd = [
            "ffmpeg", "-y",
            "-stream_loop", str(loop_count - 1),  # -1 because first play is not a "loop"
            "-i", str(pingpong_path),
            "-t", str(target_duration),
            "-vf", f"scale={w}:{h}:flags=lanczos",
            "-an",  # No audio
            "-c:v", self._codec, "-crf", str(self._crf), "-preset", self._preset,
            "-movflags", "+faststart",
            str(output_path),
        ]
        self._run_ffmpeg(cmd)

    @staticmethod
    def _probe_duration(path: Path) -> float:
        """Get video duration in seconds using ffprobe."""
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

    @staticmethod
    def _run_ffmpeg(cmd: list[str], timeout: int = 7200) -> None:
        """Run an FFmpeg command and handle errors. Default timeout: 2 hours (long video encoding)."""
        logger.debug("FFmpeg command: %s", " ".join(cmd))
        try:
            result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFmpeg timed out after {timeout}s")
        if result.returncode != 0:
            logger.error("FFmpeg stderr: %s", result.stderr[-2000:] if result.stderr else "")
            raise RuntimeError(f"FFmpeg failed with exit code {result.returncode}")

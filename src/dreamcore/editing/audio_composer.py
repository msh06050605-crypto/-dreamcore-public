"""Compose multiple audio tracks into a single playlist with crossfades."""

import json
import logging
import subprocess
from pathlib import Path

logger = logging.getLogger("dreamcore")


class AudioComposer:
    """Merges multiple audio tracks into a single playlist using FFmpeg."""

    def __init__(self, crossfade_seconds: float = 4.0, fade_in_seconds: float = 3.0,
                 fade_out_seconds: float = 5.0, audio_codec: str = "aac",
                 audio_bitrate: str = "192k"):
        self._crossfade = crossfade_seconds
        self._fade_in = fade_in_seconds
        self._fade_out = fade_out_seconds
        self._codec = audio_codec
        self._bitrate = audio_bitrate

    def compose(self, track_paths: list[Path], output_path: Path) -> Path:
        """Merge tracks into a single audio file with crossfades.

        For 1 track: just re-encode with fade in/out.
        For 2+ tracks: apply acrossfade between consecutive tracks.
        """
        if not track_paths:
            raise ValueError("No tracks provided")

        output_path.parent.mkdir(parents=True, exist_ok=True)

        if len(track_paths) == 1:
            return self._single_track(track_paths[0], output_path)

        return self._multi_track(track_paths, output_path)

    def _single_track(self, track_path: Path, output_path: Path) -> Path:
        """Re-encode a single track with fade in/out."""
        duration = self._probe_duration(track_path)
        fade_out_start = max(0, duration - self._fade_out)

        cmd = [
            "ffmpeg", "-y", "-i", str(track_path),
            "-af", f"afade=t=in:d={self._fade_in},afade=t=out:st={fade_out_start}:d={self._fade_out}",
            "-c:a", self._codec, "-b:a", self._bitrate,
            str(output_path),
        ]
        self._run_ffmpeg(cmd)
        return output_path

    def _multi_track(self, track_paths: list[Path], output_path: Path) -> Path:
        """Merge multiple tracks with acrossfade transitions."""
        durations = [self._probe_duration(p) for p in track_paths]

        # Ensure crossfade is shorter than the shortest track
        min_duration = min(durations)
        crossfade = min(self._crossfade, min_duration * 0.5)
        if crossfade != self._crossfade:
            logger.warning("Crossfade reduced from %.1fs to %.1fs (shortest track: %.1fs)",
                           self._crossfade, crossfade, min_duration)

        # Build FFmpeg inputs
        inputs = []
        for p in track_paths:
            inputs.extend(["-i", str(p)])

        # Build filter chain
        filter_parts = []
        n = len(track_paths)

        # Resample all inputs to 48000Hz to avoid acrossfade sample rate mismatch
        for i in range(n):
            filter_parts.append(f"[{i}:a]aresample=48000[r{i}];")

        # Apply fade-in to first track
        filter_parts.append(f"[r0]afade=t=in:d={self._fade_in}[a0];")

        # Chain acrossfade between tracks
        prev = "a0"
        for i in range(1, n):
            out_label = f"a{i}" if i < n - 1 else "amix"
            filter_parts.append(
                f"[{prev}][r{i}]acrossfade=d={crossfade}:c1=tri:c2=tri[{out_label}];"
            )
            prev = out_label

        # Apply fade-out to final output
        total_duration = sum(durations) - crossfade * (n - 1)
        fade_out_start = max(0, total_duration - self._fade_out)
        filter_parts.append(
            f"[amix]afade=t=out:st={fade_out_start}:d={self._fade_out}[out]"
        )

        filter_complex = "".join(filter_parts)

        cmd = [
            "ffmpeg", "-y",
            *inputs,
            "-filter_complex", filter_complex,
            "-map", "[out]",
            "-c:a", self._codec, "-b:a", self._bitrate,
            str(output_path),
        ]
        self._run_ffmpeg(cmd)
        return output_path

    @staticmethod
    def _probe_duration(path: Path) -> float:
        """Get audio duration in seconds using ffprobe."""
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
    def _run_ffmpeg(cmd: list[str], timeout: int = 3600) -> None:
        """Run an FFmpeg command and handle errors. Default timeout: 1 hour."""
        logger.debug("FFmpeg command: %s", " ".join(cmd))
        try:
            result = subprocess.run(
                cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout,
            )
        except subprocess.TimeoutExpired:
            raise RuntimeError(f"FFmpeg timed out after {timeout}s")
        if result.returncode != 0:
            logger.error("FFmpeg stderr: %s", result.stderr[-2000:] if result.stderr else "")
            raise RuntimeError(f"FFmpeg failed with exit code {result.returncode}")

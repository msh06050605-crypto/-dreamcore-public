"""Generate YouTube video metadata (title, description, tags)."""

import logging
import random
from dataclasses import dataclass, field
from pathlib import Path

import yaml
from jinja2 import Environment, FileSystemLoader

from dreamcore.interfaces.music_generator import GeneratedTrack

logger = logging.getLogger("dreamcore")


@dataclass
class VideoMetadata:
    title: str
    description: str
    tags: list[str]
    category_id: str = "10"  # Music
    privacy: str = "private"


class MetadataGenerator:
    """Generates YouTube metadata using Jinja2 templates and config."""

    def __init__(self, templates_dir: Path, default_tags: list[str],
                 title_pattern: str, ai_disclosure: bool = True):
        self._templates_dir = templates_dir
        self._default_tags = default_tags
        self._title_pattern = title_pattern
        self._ai_disclosure = ai_disclosure

        if templates_dir.exists():
            self._env = Environment(
                loader=FileSystemLoader(str(templates_dir)),
                autoescape=False,
            )
        else:
            self._env = None
            logger.warning("Templates directory not found: %s", templates_dir)

    def generate(
        self,
        tracks: list[GeneratedTrack],
        video_duration_seconds: float,
        category_id: str = "10",
        privacy: str = "private",
    ) -> VideoMetadata:
        """Generate metadata for a YouTube video."""
        duration_display = self._format_duration(video_duration_seconds)
        mood = self._pick_mood()

        title = self._render_title(mood, duration_display)
        description = self._render_description(tracks, mood, duration_display)
        tags = list(self._default_tags)

        return VideoMetadata(
            title=title[:100],  # YouTube title limit
            description=description[:5000],  # YouTube description limit
            tags=self._trim_tags(tags, max_chars=500),
            category_id=category_id,
            privacy=privacy,
        )

    def _render_title(self, mood: str, duration_display: str) -> str:
        """Render the video title from the pattern."""
        return self._title_pattern.format(
            mood=mood,
            duration=duration_display,
        )

    def _render_description(
        self, tracks: list[GeneratedTrack], mood: str, duration_display: str,
        crossfade_seconds: float = 4.0,
    ) -> str:
        """Render the video description from Jinja2 template or fallback."""
        # Build tracklist with timestamps (accounting for crossfade overlap)
        tracklist = []
        current_seconds = 0.0
        for i, track in enumerate(tracks):
            minutes = int(current_seconds // 60)
            seconds = int(current_seconds % 60)
            tracklist.append({
                "title": track.title,
                "start_minutes": minutes,
                "start_seconds": seconds,
            })
            # Subtract crossfade overlap except for the last track
            if i < len(tracks) - 1:
                current_seconds += track.duration_seconds - crossfade_seconds
            else:
                current_seconds += track.duration_seconds

        # Try Jinja2 template
        if self._env:
            try:
                template = self._env.get_template("description.txt.j2")
                return template.render(
                    mood=mood,
                    duration_display=duration_display,
                    intro_text=f"{mood} dreamcore ambient music for relaxation, study, and sleep.",
                    tracks=tracklist,
                    tags=self._default_tags,
                )
            except Exception as e:
                logger.warning("Template rendering failed: %s. Using fallback.", e)

        # Fallback: simple description
        lines = [
            f"{mood} Dreamcore Ambient Playlist | {duration_display}",
            "",
            f"{mood} dreamcore ambient music for relaxation, study, and sleep.",
            "",
            "Tracklist:",
        ]
        for t in tracklist:
            lines.append(f"{t['start_minutes']:02d}:{t['start_seconds']:02d} - {t['title']}")

        if self._ai_disclosure:
            lines.extend([
                "",
                "---",
                "This video contains AI-generated music and visuals.",
                "Music created with AI assistance. All content is original.",
            ])

        lines.append("")
        lines.append("#dreamcore #ambient #relaxing #backrooms #studymusic #sleepmusic")
        return "\n".join(lines)

    @staticmethod
    def _pick_mood() -> str:
        """Pick a random mood for variety."""
        moods = [
            "Peaceful", "Dreamy", "Ethereal", "Serene", "Floating",
            "Nostalgic", "Gentle", "Calm", "Tranquil", "Soft",
        ]
        return random.choice(moods)

    @staticmethod
    def _trim_tags(tags: list[str], max_chars: int = 500) -> list[str]:
        """Trim tags to fit within YouTube's total character limit."""
        result = []
        total = 0
        for tag in tags:
            if total + len(tag) + 1 > max_chars:  # +1 for comma separator
                break
            result.append(tag)
            total += len(tag) + 1
        return result

    @staticmethod
    def _format_duration(seconds: float) -> str:
        """Format duration for display (e.g., '30 Min', '2 Hour')."""
        hours = seconds / 3600
        if hours >= 1:
            h = int(hours)
            return f"{h} Hour" if h == 1 else f"{h} Hours"
        minutes = int(seconds / 60)
        return f"{minutes} Min"

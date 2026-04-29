from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class GeneratedThumbnail:
    file_path: Path
    resolution: tuple[int, int]


class ThumbnailGenerator(Protocol):
    def generate(
        self,
        prompt: str,
        resolution: tuple[int, int] = (1280, 720),
    ) -> GeneratedThumbnail:
        """Generate a thumbnail image from a text prompt."""
        ...

    def health_check(self) -> bool:
        """Verify the service is reachable and credentials are valid."""
        ...

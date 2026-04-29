from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass
class GeneratedClip:
    file_path: Path
    duration_seconds: float
    resolution: tuple[int, int]


class VideoGenerator(Protocol):
    def generate(
        self,
        prompt: str,
        duration_seconds: int = 10,
        resolution: tuple[int, int] = (1280, 720),
    ) -> GeneratedClip:
        """Generate a short video clip from a text prompt."""
        ...

    def health_check(self) -> bool:
        """Verify the service is reachable and credentials are valid."""
        ...

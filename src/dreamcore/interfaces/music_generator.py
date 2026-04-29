from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class GeneratedTrack:
    title: str
    file_path: Path
    duration_seconds: float
    metadata: dict = field(default_factory=dict)


class MusicGenerator(Protocol):
    def generate(
        self,
        prompt: str,
        count: int = 5,
        duration_hint_seconds: int = 300,
    ) -> list[GeneratedTrack]:
        """Generate music tracks based on a text prompt."""
        ...

    def health_check(self) -> bool:
        """Verify the service is reachable and credentials are valid."""
        ...

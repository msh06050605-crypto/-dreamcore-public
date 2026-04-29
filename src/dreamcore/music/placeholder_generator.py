"""
Placeholder music generator. Implement your own MusicGenerator that fits the
Protocol in `dreamcore.interfaces.music_generator`.

Examples of providers you might plug in: a paid music API, a local model,
your own audio assets, or any service that returns audio files matching the
GeneratedTrack contract.
"""

from pathlib import Path

from dreamcore.interfaces.music_generator import GeneratedTrack


class PlaceholderMusicGenerator:
    def __init__(self, output_dir: Path):
        self._output_dir = output_dir

    def generate(
        self,
        prompt: str,
        count: int = 5,
        duration_hint_seconds: int = 300,
    ) -> list[GeneratedTrack]:
        raise NotImplementedError(
            "No music generator is implemented. "
            "Provide a class that satisfies dreamcore.interfaces.music_generator.MusicGenerator."
        )

    def health_check(self) -> bool:
        return False

    def close(self) -> None:
        pass

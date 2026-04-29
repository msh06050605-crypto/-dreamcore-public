import shutil
from pathlib import Path
from uuid import uuid4


class FileManager:
    def __init__(self, workspace_dir: Path):
        self.workspace = workspace_dir
        self.workspace.mkdir(parents=True, exist_ok=True)

    def create_run_dir(self, run_id: str | None = None) -> Path:
        run_id = run_id or uuid4().hex[:8]
        run_dir = self.workspace / "runs" / run_id
        for sub in ("music", "video_clips", "thumbnails", "output"):
            (run_dir / sub).mkdir(parents=True, exist_ok=True)
        return run_dir

    def get_music_dir(self, run_dir: Path) -> Path:
        return run_dir / "music"

    def get_video_clips_dir(self, run_dir: Path) -> Path:
        return run_dir / "video_clips"

    def get_thumbnails_dir(self, run_dir: Path) -> Path:
        return run_dir / "thumbnails"

    def get_output_dir(self, run_dir: Path) -> Path:
        return run_dir / "output"

    def cleanup_run(self, run_dir: Path) -> None:
        if run_dir.exists():
            shutil.rmtree(run_dir)

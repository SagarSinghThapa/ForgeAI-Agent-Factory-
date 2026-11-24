"""State checkpointing, crash recovery, and concurrency lock management for the Agent Factory."""

from datetime import datetime, timezone
import json
import os
from pathlib import Path
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field

from forge.core.errors import ConcurrencyError
from forge.factory.models import FactoryStage, StageTelemetry


class StageCheckpoint(BaseModel):
    """Snapshot of a completed pipeline stage and its intermediate artifacts."""

    run_id: str
    stage_index: int
    stage: FactoryStage
    timestamp: str = Field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    telemetry: StageTelemetry
    state_data: Dict[str, Any] = Field(
        default_factory=dict, description="Paths and serialized records of intermediate stage outputs"
    )

    def save(self, file_path: Path) -> Path:
        file_path = Path(file_path)
        file_path.parent.mkdir(parents=True, exist_ok=True)
        file_path.write_text(self.model_dump_json(indent=2), encoding="utf-8")
        return file_path

    @classmethod
    def load(cls, file_path: Path) -> "StageCheckpoint":
        file_path = Path(file_path)
        data = json.loads(file_path.read_text(encoding="utf-8"))
        return cls.model_validate(data)


class RecoveryManager:
    """Manages stage-by-stage checkpoint persistence, process resumption, and concurrency locks."""

    def __init__(self, output_dir: Path):
        self.output_dir = Path(output_dir)
        self.checkpoint_dir = self.output_dir / "checkpoints"
        self.lock_file = self.output_dir / ".factory.lock"

    def acquire_lock(self, run_id: str) -> None:
        """
        Acquire atomic execution lock for the output directory.
        Raises ConcurrencyError if another active process is currently executing.
        """
        self.output_dir.mkdir(parents=True, exist_ok=True)

        if self.lock_file.exists():
            try:
                lock_info = json.loads(self.lock_file.read_text(encoding="utf-8"))
                pid = lock_info.get("pid")
                if pid and self._is_process_alive(pid):
                    raise ConcurrencyError(
                        f"Output directory '{self.output_dir}' is locked by active factory process (PID: {pid}, run_id: {lock_info.get('run_id')})."
                    )
            except (json.JSONDecodeError, OSError):
                # Lockfile was corrupt or unreadable, safely reclaim
                pass

        lock_data = {
            "pid": os.getpid(),
            "run_id": run_id,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
        self.lock_file.write_text(json.dumps(lock_data, indent=2), encoding="utf-8")

    def release_lock(self) -> None:
        """Safely release the execution lock."""
        try:
            if self.lock_file.exists():
                self.lock_file.unlink(missing_ok=True)
        except OSError:
            pass

    def save_stage_checkpoint(self, checkpoint: StageCheckpoint) -> Path:
        """Save a stage checkpoint to disk."""
        self.checkpoint_dir.mkdir(parents=True, exist_ok=True)
        file_path = self.checkpoint_dir / f"stage_{checkpoint.stage_index:02d}_{checkpoint.stage.value}.json"
        return checkpoint.save(file_path)

    def load_latest_checkpoint(self) -> Optional[StageCheckpoint]:
        """Find and load the checkpoint with the highest stage_index."""
        all_cps = self.load_all_checkpoints()
        return all_cps[-1] if all_cps else None

    def load_all_checkpoints(self) -> List[StageCheckpoint]:
        """Load all stage checkpoints ordered by stage_index."""
        if not self.checkpoint_dir.exists():
            return []

        cp_files = sorted(self.checkpoint_dir.glob("stage_*.json"))
        checkpoints: List[StageCheckpoint] = []
        for f in cp_files:
            try:
                checkpoints.append(StageCheckpoint.load(f))
            except Exception:
                continue

        checkpoints.sort(key=lambda cp: cp.stage_index)
        return checkpoints

    def _is_process_alive(self, pid: int) -> bool:
        """Check if process with given PID is currently active."""
        if pid == os.getpid():
            return True
        try:
            os.kill(pid, 0)
            return True
        except (ProcessLookupError, OSError):
            return False
        except PermissionError:
            # Process exists but belongs to another user
            return True

from pathlib import Path
from typing import Protocol


class BackupStorageAdapter(Protocol):
    async def publish_snapshot(
        self,
        *,
        snapshot_hash: str,
        snapshot_id: str,
        snapshot_date: str,
        files: dict[str, str],
    ) -> str | None:
        """Persist snapshot files and return a commit SHA when a new commit was created."""

    async def load_latest_snapshot(self) -> dict[str, object]:
        """Load the newest published snapshot for restore mode."""


class BackupEventPublisher(Protocol):
    async def publish_backup_completed(self, payload: dict[str, object]) -> None:
        """Publish a successful backup event."""

    async def publish_backup_failed(self, payload: dict[str, object]) -> None:
        """Publish a failed backup event."""


class BackupLocalWriter(Protocol):
    async def write_files(self, *, root: Path, snapshot_date: str, files: dict[str, str]) -> Path:
        """Write versioned backup files to local storage."""


__all__ = ["BackupEventPublisher", "BackupLocalWriter", "BackupStorageAdapter"]

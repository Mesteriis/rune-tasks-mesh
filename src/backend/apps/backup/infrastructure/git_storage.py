import asyncio
from dataclasses import dataclass
from pathlib import Path

from apps.backup.domain import BackupLocalWriter, BackupStorageAdapter


@dataclass(slots=True, frozen=True)
class GitBackupSettings:
    enabled: bool
    worktree_path: Path
    repository_url: str
    branch: str
    author_name: str
    author_email: str
    token: str


@dataclass(slots=True)
class GitBackupAdapter(BackupStorageAdapter):
    settings: GitBackupSettings
    writer: BackupLocalWriter

    async def publish_snapshot(self, *, snapshot_hash: str, snapshot_date: str, files: dict[str, str]) -> str | None:
        await self._ensure_worktree()
        destination = await self.writer.write_files(
            root=self.settings.worktree_path,
            snapshot_date=snapshot_date,
            files=files,
        )
        if not self.settings.enabled:
            return None

        await _run_git(self.settings.worktree_path, "add", str(destination.relative_to(self.settings.worktree_path)))
        has_changes = await _has_staged_changes(self.settings.worktree_path)
        if not has_changes:
            return None

        await _run_git(self.settings.worktree_path, "config", "user.name", self.settings.author_name)
        await _run_git(self.settings.worktree_path, "config", "user.email", self.settings.author_email)
        await _run_git(self.settings.worktree_path, "commit", "-m", f"backup: {snapshot_date} {snapshot_hash[:12]}")
        commit_sha = await _run_git(self.settings.worktree_path, "rev-parse", "HEAD")
        if self.settings.repository_url:
            await _run_git(
                self.settings.worktree_path, "push", _authenticated_remote(self.settings), self.settings.branch
            )
        return commit_sha.strip()

    async def _ensure_worktree(self) -> None:
        if (self.settings.worktree_path / ".git").exists():
            return

        self.settings.worktree_path.parent.mkdir(parents=True, exist_ok=True)
        if self.settings.repository_url:
            await _run_git(
                self.settings.worktree_path.parent,
                "clone",
                "--branch",
                self.settings.branch,
                _authenticated_remote(self.settings),
                str(self.settings.worktree_path),
            )
            return

        self.settings.worktree_path.mkdir(parents=True, exist_ok=True)
        await _run_git(self.settings.worktree_path, "init", "-b", self.settings.branch)


async def _has_staged_changes(worktree_path: Path) -> bool:
    process = await asyncio.create_subprocess_exec(
        "git",
        "-C",
        str(worktree_path),
        "diff",
        "--cached",
        "--quiet",
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    if process.returncode == 0:
        return False
    if process.returncode == 1:
        return True
    message = stderr.decode("utf-8", errors="replace").strip() or stdout.decode("utf-8", errors="replace").strip()
    raise RuntimeError(f"git staged diff failed: {message}")


async def _run_git(worktree_path: Path, *args: str) -> str:
    process = await asyncio.create_subprocess_exec(
        "git",
        "-C",
        str(worktree_path),
        *args,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE,
    )
    stdout, stderr = await process.communicate()
    if process.returncode != 0:
        message = stderr.decode("utf-8", errors="replace").strip() or stdout.decode("utf-8", errors="replace").strip()
        raise RuntimeError(f"git command failed: {message}")
    return stdout.decode("utf-8", errors="replace")


def _authenticated_remote(settings: GitBackupSettings) -> str:
    if not settings.token or not settings.repository_url.startswith("https://"):
        return settings.repository_url
    return f"https://{settings.token}@{settings.repository_url.removeprefix('https://')}"


__all__ = ["GitBackupAdapter", "GitBackupSettings"]

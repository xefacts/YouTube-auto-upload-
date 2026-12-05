"""Guaranteed ephemeral media workspace management for GitHub Actions disk safety."""

from __future__ import annotations

import contextlib
import re
import shutil
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator


@dataclass
class CleanupStats:
    """Tracks temporary media bytes freed across a pipeline run."""

    total_bytes_freed: int = 0
    workspaces_cleaned: int = 0


def _safe_slug(raw: str) -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", raw or "video").strip("._")
    return (cleaned or "video")[:48]


def directory_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    total = 0
    for item in path.rglob("*"):
        try:
            if item.is_file() or item.is_symlink():
                total += item.stat().st_size
        except OSError:
            continue
    return total


def check_free_disk_space(target_dir: Path, min_free_mb: int) -> int:
    """Verify sufficient free disk space before downloading a video. Returns free MB."""
    target_dir.mkdir(parents=True, exist_ok=True)
    usage = shutil.disk_usage(target_dir)
    free_mb = usage.free // (1024 * 1024)
    if free_mb < min_free_mb:
        raise OSError(
            f"Insufficient runner disk space at {target_dir}: {free_mb} MB free "
            f"(minimum required: {min_free_mb} MB)."
        )
    return free_mb


@contextlib.contextmanager
def temporary_video_workspace(
    base_dir: Path,
    video_key: str,
    *,
    min_free_disk_mb: int = 512,
    stats: CleanupStats | None = None,
) -> Iterator[Path]:
    """Allocate an isolated temporary directory for one video and guarantee deletion on exit."""
    check_free_disk_space(base_dir, min_free_disk_mb)
    workspace = base_dir / f"{_safe_slug(video_key)}_{uuid.uuid4().hex[:8]}"
    workspace.mkdir(parents=True, exist_ok=True)
    try:
        yield workspace
    finally:
        freed = directory_size_bytes(workspace)
        try:
            shutil.rmtree(workspace)
        except OSError:
            shutil.rmtree(workspace, ignore_errors=True)
        if stats is not None:
            stats.total_bytes_freed += freed
            stats.workspaces_cleaned += 1
        freed_mb = freed / (1024 * 1024)
        print(f"  [cleanup] Deleted temporary media workspace ({freed_mb:.2f} MB freed)")


def purge_work_directory(base_dir: Path) -> int:
    """Safety sweep at end of a run to ensure zero leftover media files remain."""
    if not base_dir.exists():
        return 0
    freed = directory_size_bytes(base_dir)
    shutil.rmtree(base_dir, ignore_errors=True)
    return freed

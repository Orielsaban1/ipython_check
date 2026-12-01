"""Validation of client-supplied file paths inside the workspace."""

from __future__ import annotations

from pathlib import PurePosixPath

from .errors import UnsafePathError


def parse_safe_workspace_path(raw_path: str) -> PurePosixPath:
    """Turn ``raw_path`` into a safe relative path, or raise ``UnsafePathError``.

    Accepts ``data/input.csv``; rejects empty names, absolute paths and any
    ``..`` segment. Backslashes count as separators. Storage adapters add a
    symlink check, which needs the real file system.
    """
    cleaned = raw_path.replace("\\", "/").strip()
    if not cleaned or cleaned in {".", "/"}:
        raise UnsafePathError("A file name is required")
    path = PurePosixPath(cleaned)
    if path.is_absolute() or ".." in path.parts:
        raise UnsafePathError(f"Path must be relative and stay inside the workspace: {raw_path!r}")
    return path

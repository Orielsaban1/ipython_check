"""A file kept in the workspace."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class StoredWorkspaceFile:
    relative_path: str  # relative to the workspace, with "/" separators
    kernel_visible_location: str  # where code in the kernel can open() it
    size_bytes: int
    modified_at: datetime

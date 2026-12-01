"""Workspace files on the local disk (the folder that is the kernel's working directory)."""

from __future__ import annotations

import asyncio
import os
import tempfile
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Final

from exec_server.adapters.storage.utils import write_chunks_with_size_limit
from exec_server.domain.errors import (
    UnsafePathError,
    WorkspaceFileNotFoundError,
    WorkspaceUnavailableError,
)
from exec_server.domain.stored_workspace_file import StoredWorkspaceFile

READ_CHUNK_BYTES: Final = 1024 * 1024


class LocalDiskWorkspaceStorage:
    def __init__(self, workspace_root: Path) -> None:
        self._workspace_root = workspace_root.resolve()

    async def save_file(
        self, path: PurePosixPath, content_chunks: AsyncIterator[bytes], maximum_bytes: int
    ) -> StoredWorkspaceFile:
        target = self._resolve_inside_workspace(path)
        temporary_file = self._create_temporary_file_next_to(target)
        try:
            size_bytes = await write_chunks_with_size_limit(temporary_file, content_chunks, maximum_bytes)
            os.replace(temporary_file, target)  # atomic: readers never see a half-written file
        except BaseException:
            temporary_file.unlink(missing_ok=True)
            raise
        return self._describe_file(target, size_bytes)

    async def get_file_info(self, path: PurePosixPath) -> StoredWorkspaceFile:
        target = self._resolve_existing_file(path)
        return self._describe_file(target, target.stat().st_size)

    async def read_file_chunks(self, path: PurePosixPath) -> AsyncIterator[bytes]:
        target = self._resolve_existing_file(path)
        with target.open("rb") as handle:
            while chunk := await asyncio.to_thread(handle.read, READ_CHUNK_BYTES):
                yield chunk

    async def list_stored_files(self) -> list[StoredWorkspaceFile]:
        return await asyncio.to_thread(self._walk_workspace)

    async def delete_file(self, path: PurePosixPath) -> None:
        self._resolve_existing_file(path).unlink()

    # ------------------------------------------------------------ helpers --
    def _resolve_inside_workspace(self, path: PurePosixPath) -> Path:
        target = (self._workspace_root / path).resolve()
        if not target.is_relative_to(self._workspace_root):
            raise UnsafePathError(f"Path leads outside the workspace: {path}")
        return target

    def _resolve_existing_file(self, path: PurePosixPath) -> Path:
        target = self._resolve_inside_workspace(path)
        if not target.is_file():
            raise WorkspaceFileNotFoundError(f"No such file: {path}")
        return target

    def _create_temporary_file_next_to(self, target: Path) -> Path:
        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            descriptor, name = tempfile.mkstemp(dir=target.parent, prefix=f".{target.name}.", suffix=".part")
        except OSError as exc:
            raise WorkspaceUnavailableError(f"Cannot write to the workspace: {exc}") from exc
        os.close(descriptor)
        return Path(name)

    def _describe_file(self, target: Path, size_bytes: int) -> StoredWorkspaceFile:
        return StoredWorkspaceFile(
            relative_path=target.relative_to(self._workspace_root).as_posix(),
            kernel_visible_location=str(target),
            size_bytes=size_bytes,
            modified_at=datetime.fromtimestamp(target.stat().st_mtime, tz=UTC),
        )

    def _walk_workspace(self) -> list[StoredWorkspaceFile]:
        if not self._workspace_root.is_dir():
            raise WorkspaceUnavailableError(f"Workspace folder does not exist: {self._workspace_root}")
        found: list[StoredWorkspaceFile] = []
        for folder, subfolders, file_names in os.walk(self._workspace_root):
            subfolders[:] = [name for name in subfolders if not name.startswith(".")]
            for file_name in file_names:
                if not file_name.startswith("."):
                    target = Path(folder) / file_name
                    found.append(self._describe_file(target, target.stat().st_size))
        return sorted(found, key=lambda stored: stored.relative_path)

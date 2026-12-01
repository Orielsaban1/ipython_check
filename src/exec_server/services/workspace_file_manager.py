"""Use case: manage the files the kernel works with."""

from __future__ import annotations

from collections.abc import AsyncIterator

from exec_server.domain.safe_workspace_path import parse_safe_workspace_path
from exec_server.domain.stored_workspace_file import StoredWorkspaceFile
from exec_server.interfaces.workspace_file_storage import WorkspaceFileStorage


class WorkspaceFileManager:
    """Upload, list, download and delete workspace files.

    Every path is checked with ``parse_safe_workspace_path`` first, so storage
    adapters only ever receive safe relative paths.
    """

    def __init__(self, file_storage: WorkspaceFileStorage, maximum_upload_bytes: int) -> None:
        self._file_storage = file_storage
        self._maximum_upload_bytes = maximum_upload_bytes

    async def upload_file(self, raw_path: str, content_chunks: AsyncIterator[bytes]) -> StoredWorkspaceFile:
        """Raises ``UnsafePathError`` or ``FileTooLargeError`` (then nothing is stored)."""
        safe_path = parse_safe_workspace_path(raw_path)
        return await self._file_storage.save_file(safe_path, content_chunks, self._maximum_upload_bytes)

    async def list_files(self) -> list[StoredWorkspaceFile]:
        return await self._file_storage.list_stored_files()

    async def open_file_for_download(self, raw_path: str) -> tuple[StoredWorkspaceFile, AsyncIterator[bytes]]:
        """The file's details and its content. Raises ``WorkspaceFileNotFoundError``."""
        safe_path = parse_safe_workspace_path(raw_path)
        file_info = await self._file_storage.get_file_info(safe_path)  # fail before any content is streamed
        return file_info, self._file_storage.read_file_chunks(safe_path)

    async def delete_file(self, raw_path: str) -> None:
        await self._file_storage.delete_file(parse_safe_workspace_path(raw_path))

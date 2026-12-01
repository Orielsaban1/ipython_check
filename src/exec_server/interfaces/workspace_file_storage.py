"""Port: files in the workspace the kernel works in."""

from __future__ import annotations

from collections.abc import AsyncIterator
from pathlib import PurePosixPath
from typing import Protocol

from exec_server.domain.stored_workspace_file import StoredWorkspaceFile


class WorkspaceFileStorage(Protocol):
    """Stores files at relative paths (already checked by ``parse_safe_workspace_path``).

    Contract:
    * ``save_file`` stores the chunks atomically (readers never see a partial
      file) and overwrites an existing file. If the data exceeds
      ``maximum_bytes`` it raises ``FileTooLargeError`` and keeps the old state.
    * ``get_file_info`` / ``read_file_chunks`` / ``delete_file`` raise
      ``WorkspaceFileNotFoundError`` for a missing file.
    * ``list_stored_files`` returns every file sorted by path (hidden files skipped).
    * Any method may raise ``UnsafePathError`` (e.g. a symlink leading out) or
      ``WorkspaceUnavailableError`` (the storage cannot be used at all).
    """

    async def save_file(
        self, path: PurePosixPath, content_chunks: AsyncIterator[bytes], maximum_bytes: int
    ) -> StoredWorkspaceFile: ...

    async def get_file_info(self, path: PurePosixPath) -> StoredWorkspaceFile: ...

    def read_file_chunks(self, path: PurePosixPath) -> AsyncIterator[bytes]: ...

    async def list_stored_files(self) -> list[StoredWorkspaceFile]: ...

    async def delete_file(self, path: PurePosixPath) -> None: ...

"""WorkspaceFileStorage kept in a dict, for tests."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import PurePosixPath

from exec_server.domain.errors import FileTooLargeError, WorkspaceFileNotFoundError, WorkspaceUnavailableError
from exec_server.domain.stored_workspace_file import StoredWorkspaceFile

_FIXED_MODIFIED_AT = datetime(2026, 1, 1, tzinfo=UTC)


class FakeWorkspaceFileStorage:
    """``unavailable=True`` makes every method raise ``WorkspaceUnavailableError``."""

    def __init__(self, unavailable: bool = False) -> None:
        self.files: dict[str, bytes] = {}
        self.unavailable = unavailable

    async def save_file(
        self, path: PurePosixPath, content_chunks: AsyncIterator[bytes], maximum_bytes: int
    ) -> StoredWorkspaceFile:
        self._fail_if_unavailable()
        content = b""
        async for chunk in content_chunks:
            content += chunk
            if len(content) > maximum_bytes:
                raise FileTooLargeError(f"File is larger than the limit of {maximum_bytes} bytes")
        self.files[path.as_posix()] = content
        return self._describe(path.as_posix())

    async def get_file_info(self, path: PurePosixPath) -> StoredWorkspaceFile:
        return self._describe(self._existing_key(path))

    async def read_file_chunks(self, path: PurePosixPath) -> AsyncIterator[bytes]:
        yield self.files[self._existing_key(path)]

    async def list_stored_files(self) -> list[StoredWorkspaceFile]:
        self._fail_if_unavailable()
        visible = [key for key in self.files if not any(part.startswith(".") for part in key.split("/"))]
        return [self._describe(key) for key in sorted(visible)]

    async def delete_file(self, path: PurePosixPath) -> None:
        del self.files[self._existing_key(path)]

    def _existing_key(self, path: PurePosixPath) -> str:
        self._fail_if_unavailable()
        key = path.as_posix()
        if key not in self.files:
            raise WorkspaceFileNotFoundError(f"No such file: {key}")
        return key

    def _describe(self, key: str) -> StoredWorkspaceFile:
        return StoredWorkspaceFile(key, f"memory://{key}", len(self.files[key]), _FIXED_MODIFIED_AT)

    def _fail_if_unavailable(self) -> None:
        if self.unavailable:
            raise WorkspaceUnavailableError("simulated: the storage is offline")

import pytest

from exec_server.domain.errors import (
    FileTooLargeError,
    UnsafePathError,
    WorkspaceFileNotFoundError,
    WorkspaceUnavailableError,
)
from exec_server.services.workspace_file_manager import WorkspaceFileManager

pytestmark = pytest.mark.anyio


async def chunks(*parts):
    for part in parts:
        yield part


# --- success --------------------------------------------------------------------


async def test_uploaded_file_is_stored_and_listed(workspace_file_manager, fake_file_storage):
    stored = await workspace_file_manager.upload_file("data/in.csv", chunks(b"a,b"))
    assert stored.relative_path == "data/in.csv"
    assert fake_file_storage.files == {"data/in.csv": b"a,b"}
    assert [f.relative_path for f in await workspace_file_manager.list_files()] == ["data/in.csv"]


async def test_backslash_path_is_normalised(workspace_file_manager, fake_file_storage):
    await workspace_file_manager.upload_file("data\\in.csv", chunks(b"x"))
    assert list(fake_file_storage.files) == ["data/in.csv"]


async def test_opened_file_gives_details_and_content(workspace_file_manager):
    await workspace_file_manager.upload_file("a.txt", chunks(b"hello"))
    file_info, content_chunks = await workspace_file_manager.open_file_for_download("a.txt")
    assert file_info.size_bytes == 5
    assert b"".join([chunk async for chunk in content_chunks]) == b"hello"


async def test_deleted_file_is_gone(workspace_file_manager, fake_file_storage):
    await workspace_file_manager.upload_file("a.txt", chunks(b"x"))
    await workspace_file_manager.delete_file("a.txt")
    assert fake_file_storage.files == {}


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize("raw_path", ["../evil.py", "/etc/passwd", ""], ids=["parent", "absolute", "empty"])
async def test_unsafe_upload_path_is_rejected_and_nothing_stored(workspace_file_manager, fake_file_storage, raw_path):
    with pytest.raises(UnsafePathError):
        await workspace_file_manager.upload_file(raw_path, chunks(b"x"))
    assert fake_file_storage.files == {}


async def test_upload_over_the_limit_is_rejected_and_nothing_stored(workspace_file_manager, fake_file_storage):
    with pytest.raises(FileTooLargeError, match="limit of 10 bytes"):
        await workspace_file_manager.upload_file("big.bin", chunks(b"x" * 11))
    assert fake_file_storage.files == {}


async def test_opening_a_missing_file_raises(workspace_file_manager):
    with pytest.raises(WorkspaceFileNotFoundError, match=r"nope\.txt"):
        await workspace_file_manager.open_file_for_download("nope.txt")


async def test_deleting_with_an_unsafe_path_raises(workspace_file_manager):
    with pytest.raises(UnsafePathError):
        await workspace_file_manager.delete_file("../x")


async def test_unavailable_storage_raises(failing_file_storage):
    manager = WorkspaceFileManager(failing_file_storage, maximum_upload_bytes=10)
    with pytest.raises(WorkspaceUnavailableError, match="offline"):
        await manager.list_files()

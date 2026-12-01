from pathlib import PurePosixPath

import pytest

from exec_server.domain.errors import FileTooLargeError, WorkspaceFileNotFoundError

pytestmark = pytest.mark.anyio


async def chunks(*parts: bytes):
    for part in parts:
        yield part


async def read_whole_file(storage, path):
    return b"".join([chunk async for chunk in storage.read_file_chunks(PurePosixPath(path))])


# --- success --------------------------------------------------------------------


async def test_saved_file_can_be_read_back(any_file_storage):
    stored = await any_file_storage.save_file(PurePosixPath("a.txt"), chunks(b"hel", b"lo"), maximum_bytes=100)
    assert (stored.relative_path, stored.size_bytes) == ("a.txt", 5)
    assert await read_whole_file(any_file_storage, "a.txt") == b"hello"


async def test_file_can_be_saved_into_a_subfolder(any_file_storage):
    await any_file_storage.save_file(PurePosixPath("data/in.csv"), chunks(b"a,b"), maximum_bytes=100)
    assert (await any_file_storage.get_file_info(PurePosixPath("data/in.csv"))).size_bytes == 3


async def test_saving_again_overwrites_the_file(any_file_storage):
    await any_file_storage.save_file(PurePosixPath("a.txt"), chunks(b"old"), maximum_bytes=100)
    await any_file_storage.save_file(PurePosixPath("a.txt"), chunks(b"new!"), maximum_bytes=100)
    assert await read_whole_file(any_file_storage, "a.txt") == b"new!"


async def test_file_exactly_at_the_limit_is_saved(any_file_storage):
    stored = await any_file_storage.save_file(PurePosixPath("a.bin"), chunks(b"12345"), maximum_bytes=5)
    assert stored.size_bytes == 5


async def test_listing_is_sorted_and_skips_hidden_files(any_file_storage):
    for name in ("b.txt", "a/c.txt", ".hidden"):
        await any_file_storage.save_file(PurePosixPath(name), chunks(b"x"), maximum_bytes=10)
    assert [f.relative_path for f in await any_file_storage.list_stored_files()] == ["a/c.txt", "b.txt"]


async def test_empty_storage_lists_nothing(any_file_storage):
    assert await any_file_storage.list_stored_files() == []


async def test_deleted_file_is_gone(any_file_storage):
    await any_file_storage.save_file(PurePosixPath("a.txt"), chunks(b"x"), maximum_bytes=10)
    await any_file_storage.delete_file(PurePosixPath("a.txt"))
    assert await any_file_storage.list_stored_files() == []


# --- failure --------------------------------------------------------------------


async def test_file_over_the_limit_raises_and_stores_nothing(any_file_storage):
    with pytest.raises(FileTooLargeError, match="limit of 5 bytes"):
        await any_file_storage.save_file(PurePosixPath("big.bin"), chunks(b"123", b"456"), maximum_bytes=5)
    assert await any_file_storage.list_stored_files() == []


async def test_too_large_overwrite_keeps_the_old_file(any_file_storage):
    await any_file_storage.save_file(PurePosixPath("a.txt"), chunks(b"old"), maximum_bytes=5)
    with pytest.raises(FileTooLargeError):
        await any_file_storage.save_file(PurePosixPath("a.txt"), chunks(b"much too long"), maximum_bytes=5)
    assert await read_whole_file(any_file_storage, "a.txt") == b"old"


@pytest.mark.parametrize("method_name", ["get_file_info", "delete_file"])
async def test_missing_file_raises(any_file_storage, method_name):
    with pytest.raises(WorkspaceFileNotFoundError, match="No such file"):
        await getattr(any_file_storage, method_name)(PurePosixPath("nope.txt"))


async def test_reading_a_missing_file_raises(any_file_storage):
    with pytest.raises(WorkspaceFileNotFoundError, match="No such file"):
        await read_whole_file(any_file_storage, "nope.txt")

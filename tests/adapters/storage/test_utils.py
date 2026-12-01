import pytest

from exec_server.adapters.storage.utils import write_chunks_with_size_limit
from exec_server.domain.errors import FileTooLargeError

pytestmark = pytest.mark.anyio


async def chunks(*parts):
    for part in parts:
        yield part


async def test_chunks_are_written_and_sized(tmp_path):
    target = tmp_path / "out.bin"
    assert await write_chunks_with_size_limit(target, chunks(b"ab", b"cd"), maximum_bytes=4) == 4
    assert target.read_bytes() == b"abcd"


async def test_writing_past_the_limit_raises(tmp_path):
    with pytest.raises(FileTooLargeError, match="limit of 3 bytes"):
        await write_chunks_with_size_limit(tmp_path / "out.bin", chunks(b"ab", b"cd"), maximum_bytes=3)

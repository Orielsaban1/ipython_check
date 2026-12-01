import pytest

from exec_server.servers.tcp.utils import is_blank_line, send_line

pytestmark = pytest.mark.anyio


class RecordingWriter:
    """Stands in for asyncio.StreamWriter and records what was written."""

    def __init__(self) -> None:
        self.written = b""
        self.drained = False

    def write(self, data: bytes) -> None:
        self.written += data

    async def drain(self) -> None:
        self.drained = True


async def test_a_message_is_sent_as_one_flushed_line():
    writer = RecordingWriter()
    await send_line(writer, b'{"ok":true}')
    assert (writer.written, writer.drained) == (b'{"ok":true}\n', True)


@pytest.mark.parametrize("line, blank", [(b"\n", True), (b"  \r\n", True), (b'{"a":1}\n', False)], ids=str)
def test_blank_lines_are_recognised(line, blank):
    assert is_blank_line(line) is blank

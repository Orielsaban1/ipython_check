import asyncio
import os
import signal

import pytest

from exec_server.domain.errors import WorkspaceUnavailableError
from exec_server.utils import create_shutdown_event_on_signals, ensure_writable_folder


def test_missing_folder_is_created(tmp_path):
    folder = ensure_writable_folder(tmp_path / "a" / "b")
    assert folder.is_dir()


def test_path_that_is_a_file_raises(tmp_path):
    a_file = tmp_path / "file.txt"
    a_file.write_text("x")
    with pytest.raises(WorkspaceUnavailableError, match="Cannot create workspace folder"):
        ensure_writable_folder(a_file)


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write into read-only folders")
def test_read_only_folder_raises(tmp_path):
    tmp_path.chmod(0o500)
    try:
        with pytest.raises(WorkspaceUnavailableError, match="not writable"):
            ensure_writable_folder(tmp_path)
    finally:
        tmp_path.chmod(0o700)


@pytest.mark.anyio
async def test_shutdown_event_is_set_by_the_signal():
    shutdown_requested = create_shutdown_event_on_signals([signal.SIGUSR1])
    try:
        os.kill(os.getpid(), signal.SIGUSR1)
        await asyncio.wait_for(shutdown_requested.wait(), 2)
    finally:
        asyncio.get_running_loop().remove_signal_handler(signal.SIGUSR1)
    assert shutdown_requested.is_set()

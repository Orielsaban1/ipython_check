"""Behaviour specific to files on the local disk."""

import os
from pathlib import PurePosixPath

import pytest

from exec_server.adapters.storage.local_disk_workspace_storage import LocalDiskWorkspaceStorage
from exec_server.domain.errors import FileTooLargeError, UnsafePathError, WorkspaceUnavailableError

pytestmark = pytest.mark.anyio


async def chunks(*parts):
    for part in parts:
        yield part


async def test_saved_file_is_on_disk_where_the_kernel_can_open_it(local_disk_storage, workspace_root):
    stored = await local_disk_storage.save_file(PurePosixPath("data/in.csv"), chunks(b"a,b"), maximum_bytes=100)
    assert stored.kernel_visible_location == str(workspace_root / "data" / "in.csv")
    assert (workspace_root / "data" / "in.csv").read_bytes() == b"a,b"


async def test_failed_save_leaves_no_temporary_files(local_disk_storage, workspace_root):
    with pytest.raises(FileTooLargeError):
        await local_disk_storage.save_file(PurePosixPath("big.bin"), chunks(b"x" * 10), maximum_bytes=5)
    assert list(workspace_root.iterdir()) == []


async def test_symlink_leading_outside_is_rejected(local_disk_storage, workspace_root, tmp_path):
    outside_folder = tmp_path / "outside"
    outside_folder.mkdir()
    (workspace_root / "link").symlink_to(outside_folder)
    with pytest.raises(UnsafePathError, match="outside the workspace"):
        await local_disk_storage.save_file(PurePosixPath("link/evil.py"), chunks(b"x"), maximum_bytes=10)
    assert list(outside_folder.iterdir()) == []


async def test_listing_a_missing_workspace_raises(tmp_path):
    storage = LocalDiskWorkspaceStorage(tmp_path / "gone")
    with pytest.raises(WorkspaceUnavailableError, match="does not exist"):
        await storage.list_stored_files()


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write into read-only folders")
async def test_saving_into_a_read_only_workspace_raises(local_disk_storage, workspace_root):
    workspace_root.chmod(0o500)
    try:
        with pytest.raises(WorkspaceUnavailableError, match="Cannot write"):
            await local_disk_storage.save_file(PurePosixPath("a.txt"), chunks(b"x"), maximum_bytes=10)
    finally:
        workspace_root.chmod(0o700)
    assert list(workspace_root.iterdir()) == []

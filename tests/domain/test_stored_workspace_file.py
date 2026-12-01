import dataclasses

import pytest

from exec_server.domain.stored_workspace_file import StoredWorkspaceFile


def test_stored_file_holds_its_details(fixed_now):
    stored = StoredWorkspaceFile("a.py", "/ws/a.py", 3, fixed_now)
    assert (stored.relative_path, stored.kernel_visible_location, stored.size_bytes) == ("a.py", "/ws/a.py", 3)


def test_stored_file_cannot_be_changed(fixed_now):
    stored = StoredWorkspaceFile("a.py", "/ws/a.py", 3, fixed_now)
    with pytest.raises(dataclasses.FrozenInstanceError):
        stored.size_bytes = 4  # type: ignore[misc]
    assert stored.size_bytes == 3

from pathlib import PurePosixPath

import pytest

from exec_server.domain.errors import UnsafePathError
from exec_server.domain.safe_workspace_path import parse_safe_workspace_path


@pytest.mark.parametrize(
    "raw_path, expected",
    [("a.py", "a.py"), ("data/in.csv", "data/in.csv"), ("data\\in.csv", "data/in.csv"), (" x.txt ", "x.txt")],
    ids=["file", "subfolder", "backslash", "spaces"],
)
def test_safe_paths_are_accepted(raw_path, expected):
    assert parse_safe_workspace_path(raw_path) == PurePosixPath(expected)


@pytest.mark.parametrize(
    "raw_path",
    ["", ".", "/", "/etc/passwd", "../x", "a/../../x", "..\\x"],
    ids=["empty", "dot", "root", "absolute", "parent", "nested-parent", "backslash-parent"],
)
def test_unsafe_paths_are_rejected(raw_path):
    with pytest.raises(UnsafePathError):
        parse_safe_workspace_path(raw_path)

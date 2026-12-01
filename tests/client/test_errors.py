import pytest

from exec_client.errors import ExecServerRequestError


def test_error_keeps_status_type_and_message():
    error = ExecServerRequestError(503, "QueueFullError", "line is full")
    assert (error.status, error.error_type, error.message) == (503, "QueueFullError", "line is full")


def test_error_text_names_type_and_status():
    with pytest.raises(ExecServerRequestError, match=r"QueueFullError \(503\): line is full"):
        raise ExecServerRequestError(503, "QueueFullError", "line is full")

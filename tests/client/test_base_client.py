"""ExecClient's commands, checked through a child that records what it would send."""

import pytest

from exec_client.base_client import ExecClient, build_job
from exec_client.constants import Command


class RecordingClient(ExecClient):
    """Records every command instead of sending it."""

    def __init__(self) -> None:
        super().__init__("host", 1)
        self.sent: list[tuple[Command, dict]] = []

    def _send_command(self, command, arguments):
        self.sent.append((command, arguments))
        return {"status": "ok"} if command is not Command.LIST_FILES else []


@pytest.fixture
def recording_client():
    """A client that records commands instead of sending them."""
    return RecordingClient()


def test_execute_sends_only_the_given_options(recording_client):
    recording_client.execute("x = 1", return_variables=["x"])
    assert recording_client.sent == [(Command.EXECUTE, {"code": "x = 1", "return_variables": ["x"]})]


def test_execute_sends_variables_and_timeout(recording_client):
    recording_client.execute("y", variables={"y": 2}, timeout=5)
    assert recording_client.sent[0][1] == {"code": "y", "variables": {"y": 2}, "timeout": 5}


@pytest.mark.parametrize(
    "method_name, command",
    [
        ("ping", Command.PING),
        ("kernel_status", Command.KERNEL_STATUS),
        ("interrupt_kernel", Command.INTERRUPT_KERNEL),
        ("restart_kernel", Command.RESTART_KERNEL),
        ("list_files", Command.LIST_FILES),
        ("show_settings", Command.SHOW_SETTINGS),
    ],
)
def test_each_method_sends_its_command(recording_client, method_name, command):
    getattr(recording_client, method_name)()
    assert recording_client.sent == [(command, {})]


def test_job_with_zero_timeout_keeps_it_so_the_server_can_reject_it():
    assert build_job("1", timeout=0) == {"code": "1", "timeout": 0}


def test_client_without_a_transport_cannot_be_created():
    with pytest.raises(TypeError, match="abstract"):
        ExecClient("host", 1)  # type: ignore[abstract]

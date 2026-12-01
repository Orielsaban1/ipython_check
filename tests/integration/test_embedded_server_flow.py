"""ExecServer end to end: the real kernel, real sockets, real clients."""

import socket
import threading
import time

import pytest

from exec_client import HttpExecClient, TcpExecClient, UdpExecClient, connect
from exec_server import ExecServer, ServerBindError, WorkspaceUnavailableError

CLIENT_TIMEOUT_SECONDS = 30
INTERRUPT_DEADLINE_SECONDS = 20


@pytest.fixture
def real_server(tmp_path):
    """A running TCP ExecServer with a real kernel on a free port; stopped after the test."""
    with ExecServer("tcp", port=0, workspace_dir=tmp_path / "workspace") as server:
        yield server
        # Teardown (leaving the with block) stops the server and its kernel


# --- success --------------------------------------------------------------------


@pytest.mark.parametrize(
    ("transport", "client_class"),
    [
        pytest.param("tcp", TcpExecClient, id="tcp"),
        pytest.param("udp", UdpExecClient, id="udp"),
        pytest.param("http", HttpExecClient, id="http"),
    ],
)
def test_each_transport_serves_code_to_its_client(tmp_path, transport, client_class):
    with ExecServer(transport, port=0, workspace_dir=tmp_path) as server:
        client = client_class(*server.address, timeout_seconds=CLIENT_TIMEOUT_SECONDS)
        assert client.execute("10 + 20")["result"] == "30"
    assert not server.is_running


def test_two_servers_run_side_by_side_with_separate_kernels(tmp_path):
    with (
        ExecServer("tcp", port=0, workspace_dir=tmp_path / "one") as first,
        ExecServer("tcp", port=0, workspace_dir=tmp_path / "two") as second,
    ):
        first.execute("owner = 'first'")
        second.execute("owner = 'second'")
        assert (first.execute("owner")["result"], second.execute("owner")["result"]) == ("'first'", "'second'")


def test_named_connection_reaches_the_server(real_server):
    host, port = real_server.address
    worker = connect("worker", transport="tcp", parameters={"host": host, "port": port})
    real_server.execute("x = 21")
    assert worker.send_command("x * 2")["result"] == "42"


def test_kernel_reads_an_uploaded_file(real_server, tmp_path):
    local_file = tmp_path / "data.txt"
    local_file.write_text("hello")
    real_server.upload_file(local_file)
    assert real_server.execute("open('data.txt').read()")["result"] == "'hello'"


def test_restart_clears_the_variables(real_server):
    real_server.execute("gone_after_restart = 1")
    real_server.restart_kernel()
    assert real_server.execute("gone_after_restart")["error"]["ename"] == "NameError"


def test_interrupt_from_another_thread_stops_running_code(real_server):
    results = []
    runner = threading.Thread(target=lambda: results.append(real_server.execute("import time; time.sleep(30)")))
    runner.start()
    deadline = time.monotonic() + INTERRUPT_DEADLINE_SECONDS
    # "busy" can show a moment before the kernel enters sleep(); an interrupt sent then is lost, so repeat it
    while runner.is_alive() and time.monotonic() < deadline:
        if real_server.kernel_status()["busy"]:
            real_server.interrupt_kernel()
        runner.join(timeout=0.5)
    assert results and results[0]["error"]["ename"] == "KeyboardInterrupt"


def test_stop_frees_the_port(tmp_path):
    server = ExecServer("tcp", port=0, workspace_dir=tmp_path).start()
    port = server.address[1]
    server.stop()
    with socket.create_server(("127.0.0.1", port)):  # fails if the port is still taken
        pass


# --- failure --------------------------------------------------------------------


def test_port_in_use_raises_from_start(tmp_path):
    with socket.create_server(("127.0.0.1", 0)) as blocker:
        server = ExecServer("tcp", port=blocker.getsockname()[1], workspace_dir=tmp_path)
        with pytest.raises(ServerBindError):
            server.start()
    assert not server.is_running


def test_workspace_that_is_a_file_raises_from_start(tmp_path):
    not_a_folder = tmp_path / "file.txt"
    not_a_folder.write_text("x")
    server = ExecServer("tcp", port=0, workspace_dir=not_a_folder)
    with pytest.raises(WorkspaceUnavailableError):
        server.start()
    assert not server.is_running

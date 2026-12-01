"""Controlling the real kernel through the real servers."""

import threading
import time

from exec_client import TcpExecClient
from exec_server.domain.errors import KernelUnavailableError
from exec_server.domain.server_kind import ServerKind

# --- success --------------------------------------------------------------------


def test_status_shows_a_live_kernel_over_every_server(any_live_client):
    status = any_live_client.kernel_status()
    assert status["alive"] is True and status["executions"] >= 0


def test_restart_clears_variables(http_client, unique_name):
    http_client.execute(f"{unique_name} = 1")
    http_client.restart_kernel()
    assert http_client.execute(unique_name)["error"]["ename"] == "NameError"


def test_interrupt_stops_long_running_code_but_keeps_variables(http_client, tcp_client, unique_name):
    tcp_client.execute(f"{unique_name} = 'kept'")
    results = {}
    worker = threading.Thread(target=lambda: results.update(r=tcp_client.execute("import time\ntime.sleep(30)")))
    worker.start()
    time.sleep(1)
    http_client.interrupt_kernel()
    worker.join(timeout=20)
    assert results["r"]["error"]["ename"] == "KeyboardInterrupt"
    assert http_client.execute(unique_name)["result"] == "'kept'"


def test_preloaded_library_is_ready_after_every_restart(make_settings, start_live_exec_server, tmp_path):
    workspace = tmp_path / "ws"
    workspace.mkdir()
    (workspace / "preloaded_lib.py").write_text("def hello():\n    return 'hello from the library'\n")
    settings = make_settings(
        workspace_dir=workspace, enabled_servers=("tcp",), kernel_preload_modules=("preloaded_lib",)
    )
    server = start_live_exec_server(settings)
    client = TcpExecClient("127.0.0.1", server.port_of(ServerKind.TCP), timeout_seconds=90)
    assert client.execute("preloaded_lib.hello()")["result"] == "'hello from the library'"
    client.restart_kernel()
    assert client.execute("preloaded_lib.hello()")["result"] == "'hello from the library'"


# --- failure --------------------------------------------------------------------


def test_unknown_kernel_name_stops_startup(make_settings, run_server_until_it_fails):
    error = run_server_until_it_fails(make_settings(kernel_name="no-such-kernel", enabled_servers=("tcp",)))
    assert isinstance(error, KernelUnavailableError)
    assert "no-such-kernel" in str(error)


def test_missing_preloaded_library_is_reported_in_the_status(make_settings, start_live_exec_server):
    settings = make_settings(enabled_servers=("tcp",), kernel_preload_modules=("missing_lib_xyz",))
    server = start_live_exec_server(settings)
    status = TcpExecClient("127.0.0.1", server.port_of(ServerKind.TCP), timeout_seconds=90).kernel_status()
    assert status["alive"] is True
    assert "missing_lib_xyz" in status["startup_error"]

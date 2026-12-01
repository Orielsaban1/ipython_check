"""ExecServer with fake services (no real kernel). Real-kernel flows: tests/integration/test_embedded_server_flow.py."""

import pytest

from exec_client import TcpExecClient
from exec_server import ConfigError, ExecServer
from exec_server.domain.errors import InvalidJobError, WorkspaceFileNotFoundError


@pytest.fixture
def fake_server(unstarted_fake_application_services, tmp_path):
    """A running TCP ExecServer on a free port, around fake services; stopped after the test."""
    with ExecServer(
        "tcp", port=0, workspace_dir=tmp_path, application_services=unstarted_fake_application_services
    ) as server:
        yield server
        # Teardown (leaving the with block) stops the server after the test


# --- settings (success) ---------------------------------------------------------


def test_settings_enable_only_the_chosen_server(tmp_path):
    server = ExecServer(" UDP ", host="0.0.0.0", port=9100, workspace_dir=tmp_path, api_key="k")
    assert server.settings.enabled_servers == ("udp",)
    assert (server.settings.bind_host, server.settings.udp_port, server.settings.api_key) == ("0.0.0.0", 9100, "k")


def test_without_a_port_the_transport_default_is_used(tmp_path):
    assert ExecServer("tcp", workspace_dir=tmp_path).settings.tcp_port == 8001


def test_a_server_that_was_not_started_reports_stopped(tmp_path):
    server = ExecServer("tcp", workspace_dir=tmp_path)
    server.stop()  # stopping a server that never started is fine
    assert not server.is_running
    assert repr(server) == "ExecServer('tcp', stopped)"


# --- settings (failure) ---------------------------------------------------------


def test_unknown_transport_raises():
    with pytest.raises(ConfigError, match="smtp"):
        ExecServer("smtp")


def test_unknown_setting_raises():
    with pytest.raises(ConfigError, match="unknown setting"):
        ExecServer("tcp", no_such_setting=1)


@pytest.mark.parametrize("setting", ["enabled_servers", "bind_host", "tcp_port"])
def test_settings_chosen_by_the_arguments_are_rejected_as_keywords(setting):
    with pytest.raises(ConfigError, match=setting):
        ExecServer("tcp", **{setting: "x"})


def test_invalid_port_raises():
    with pytest.raises(ConfigError, match="port"):
        ExecServer("tcp", port=70_000)


def test_address_of_a_stopped_server_raises(tmp_path):
    with pytest.raises(RuntimeError, match="not running"):
        _ = ExecServer("tcp", workspace_dir=tmp_path).address


def test_commands_before_start_raise(tmp_path):
    with pytest.raises(RuntimeError, match="not running"):
        ExecServer("tcp", workspace_dir=tmp_path).execute("1")


# --- commands on the server object (success) ------------------------------------


def test_execute_returns_the_result_dict(fake_server):
    result = fake_server.execute("x = n * 2\nprint('hi')", variables={"n": 5}, return_variables=["x"])
    assert (result["status"], result["stdout"], result["variables"]) == ("ok", "hi\n", {"x": 10})


def test_server_object_and_network_client_share_one_kernel(fake_server):
    fake_server.execute("shared = 'from the server object'")
    client = TcpExecClient(*fake_server.address, timeout_seconds=10)
    assert client.execute("shared")["result"] == "'from the server object'"


def test_kernel_status_and_settings(fake_server, unstarted_fake_application_services):
    assert fake_server.kernel_status()["alive"] is True
    expected = unstarted_fake_application_services.settings.to_public_dict()  # the services' own settings
    assert fake_server.show_settings()["settings"] == expected


def test_restart_kernel_counts_the_restart(fake_server):
    fake_server.restart_kernel()
    assert fake_server.kernel_status()["restarts"] == 1


def test_upload_list_download_delete_a_file(fake_server, tmp_path):
    local_file = tmp_path / "data.txt"
    local_file.write_bytes(b"hello")
    assert fake_server.upload_file(local_file)["path"] == "data.txt"
    assert [file["path"] for file in fake_server.list_files()] == ["data.txt"]
    assert fake_server.download_file("data.txt") == b"hello"
    fake_server.delete_file("data.txt")
    assert fake_server.list_files() == []


def test_upload_can_rename_the_file(fake_server, tmp_path):
    local_file = tmp_path / "data.txt"
    local_file.write_bytes(b"hello")
    assert fake_server.upload_file(local_file, "inputs/renamed.txt")["path"] == "inputs/renamed.txt"


# --- commands on the server object (failure) ------------------------------------


def test_invalid_job_raises_and_runs_nothing(fake_server):
    with pytest.raises(InvalidJobError, match="not valid"):
        fake_server.execute("1", variables={"not valid": 1})
    assert fake_server.kernel_status()["executions"] == 0


def test_downloading_a_missing_file_raises(fake_server):
    with pytest.raises(WorkspaceFileNotFoundError):
        fake_server.download_file("missing.txt")


def test_starting_twice_raises(fake_server):
    with pytest.raises(RuntimeError, match="already started"):
        fake_server.start()
    assert fake_server.is_running  # the first start is unaffected

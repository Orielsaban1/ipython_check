"""The composition root: which settings sources are used, and that wiring builds the right objects."""

import json

import pytest

from exec_server.adapters.settings.environment_settings_source import EnvironmentVariablesSettingsSource
from exec_server.adapters.settings.json_file_settings_source import JsonFileSettingsSource
from exec_server.container import (
    SERVER_BUILDERS,
    build_application_services,
    build_enabled_servers,
    build_settings_sources,
    load_settings_from_all_sources,
)
from exec_server.domain.errors import ConfigError, WorkspaceUnavailableError
from exec_server.servers.tcp.tcp_server import TcpServer
from exec_server.servers.udp.udp_server import UdpServer


@pytest.fixture
def config_file(tmp_path):
    """A config.json in tmp_path setting tcp_port=7001."""
    path = tmp_path / "config.json"
    path.write_text(json.dumps({"tcp_port": 7001}))
    return path


# --- settings sources -----------------------------------------------------------


def test_sources_are_json_file_then_environment(tmp_path):
    sources = build_settings_sources(None, {}, tmp_path)
    assert [type(s) for s in sources] == [JsonFileSettingsSource, EnvironmentVariablesSettingsSource]


def test_config_json_in_the_working_directory_is_used_automatically(config_file, tmp_path):
    assert load_settings_from_all_sources(None, {}, tmp_path).tcp_port == 7001


def test_config_file_environment_variable_is_used(config_file, tmp_path):
    other = tmp_path / "elsewhere"
    other.mkdir()
    assert load_settings_from_all_sources(None, {"CONFIG_FILE": str(config_file)}, other).tcp_port == 7001


def test_command_line_path_wins_over_the_environment_variable(tmp_path):
    (tmp_path / "cli.json").write_text(json.dumps({"tcp_port": 1111}))
    (tmp_path / "env.json").write_text(json.dumps({"tcp_port": 2222}))
    settings = load_settings_from_all_sources("cli.json", {"CONFIG_FILE": "env.json"}, tmp_path)
    assert settings.tcp_port == 1111


def test_environment_overrides_the_json_file(config_file, tmp_path):
    assert load_settings_from_all_sources(None, {"TCP_PORT": "7002"}, tmp_path).tcp_port == 7002


def test_without_any_file_the_defaults_are_used(tmp_path):
    assert load_settings_from_all_sources(None, {}, tmp_path).tcp_port == 8001


def test_named_config_file_that_is_missing_raises(tmp_path):
    with pytest.raises(ConfigError, match="Config file not found"):
        load_settings_from_all_sources("missing.json", {}, tmp_path)


# --- servers --------------------------------------------------------------------


def test_every_known_server_has_a_builder():
    assert set(SERVER_BUILDERS) == {"http", "tcp", "udp"}


@pytest.mark.anyio
async def test_enabled_socket_servers_are_built_in_order(make_settings, fake_application_services):
    servers = build_enabled_servers(make_settings(enabled_servers=("udp", "tcp", "udp")), fake_application_services)
    assert [type(server) for server in servers] == [UdpServer, TcpServer]  # duplicates dropped


@pytest.mark.anyio
async def test_unknown_server_name_raises(make_settings, fake_application_services):
    with pytest.raises(ConfigError, match=r"unknown server\(s\) \['ftp'\]"):
        build_enabled_servers(make_settings(enabled_servers=("tcp", "ftp")), fake_application_services)


@pytest.mark.anyio
async def test_http_server_is_built_when_fastapi_is_installed(make_settings, fake_application_services):
    pytest.importorskip("fastapi", reason="FastAPI not installed")
    pytest.importorskip("uvicorn", reason="uvicorn not installed")
    from exec_server.servers.http import HttpServer

    [server] = build_enabled_servers(make_settings(enabled_servers=("http",)), fake_application_services)
    assert isinstance(server, HttpServer)


# --- services -------------------------------------------------------------------


def test_services_are_wired_with_the_real_kernel(make_settings):
    pytest.importorskip("jupyter_client", reason="jupyter_client not installed")
    from exec_server.adapters.kernel.jupyter_ipython_kernel import JupyterIPythonKernel

    settings = make_settings()
    services = build_application_services(settings)
    assert services.settings is settings
    assert isinstance(services.kernel_manager._kernel, JupyterIPythonKernel)
    assert settings.workspace_dir.is_dir()  # the workspace folder was created


def test_workspace_that_is_a_file_raises(make_settings, tmp_path):
    pytest.importorskip("jupyter_client", reason="jupyter_client not installed")
    not_a_folder = tmp_path / "file.txt"
    not_a_folder.write_text("x")
    with pytest.raises(WorkspaceUnavailableError, match="Cannot create workspace folder"):
        build_application_services(make_settings(workspace_dir=not_a_folder))

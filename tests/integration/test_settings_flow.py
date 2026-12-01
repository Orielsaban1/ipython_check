"""Settings end to end: a real config file and environment, read by the real program."""

import json
import socket

import pytest

from exec_client import HttpExecClient
from exec_server.__main__ import main
from exec_server.container import load_settings_from_all_sources
from exec_server.domain.errors import ConfigError, ServerBindError
from exec_server.domain.server_kind import ServerKind

# --- success --------------------------------------------------------------------


def test_config_file_and_environment_reach_the_running_server(tmp_path, start_live_exec_server):
    (tmp_path / "config.json").write_text(
        json.dumps({"enabled_servers": ["http"], "http_port": 0, "workspace_dir": "ws", "exec_timeout_default": 7})
    )
    settings = load_settings_from_all_sources(None, {"MAX_QUEUE_SIZE": "9"}, tmp_path)
    server = start_live_exec_server(settings)
    shown = HttpExecClient("127.0.0.1", server.port_of(ServerKind.HTTP)).show_settings()["settings"]
    assert (shown["exec_timeout_default"], shown["max_queue_size"]) == (7.0, 9)
    assert shown["workspace_dir"] == str((tmp_path / "ws").resolve())


def test_only_the_enabled_servers_start(make_settings, start_live_exec_server):
    server = start_live_exec_server(make_settings(enabled_servers=("udp",)))
    assert [s.server_kind for s in server.servers] == ["udp"]


def test_print_config_shows_the_merged_settings(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.json").write_text(json.dumps({"tcp_port": 7100, "kernel_preload_modules": ["my_library"]}))
    monkeypatch.setenv("UDP_PORT", "7200")
    assert main(["--print-config"]) == 0
    settings = json.loads(capsys.readouterr().out)["settings"]
    assert (settings["tcp_port"], settings["udp_port"], settings["kernel_preload_modules"]) == (
        7100,
        7200,
        ["my_library"],
    )


# --- failure --------------------------------------------------------------------


def test_unknown_server_name_stops_startup(make_settings):
    with pytest.raises(ConfigError, match="smtp"):
        make_settings(enabled_servers=("tcp", "smtp"))


def test_port_already_in_use_stops_startup(make_settings, run_server_until_it_fails):
    blocker = socket.create_server(("127.0.0.1", 0))
    try:
        error = run_server_until_it_fails(make_settings(enabled_servers=("tcp",), tcp_port=blocker.getsockname()[1]))
    finally:
        blocker.close()
    assert isinstance(error, ServerBindError)


def test_broken_config_file_exits_with_code_2(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.json").write_text('{"enabled_servers": "http"}')
    assert main([]) == 2
    assert "must be a list of strings" in capsys.readouterr().err

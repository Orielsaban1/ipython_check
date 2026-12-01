import json

import pytest

import exec_server
from exec_server.__main__ import main, parse_command_line_arguments, render_settings_report
from exec_server.settings import Settings


def test_arguments_default_to_no_config_and_serving():
    arguments = parse_command_line_arguments([])
    assert (arguments.config, arguments.print_config) == (None, False)


def test_config_and_print_flags_are_read():
    arguments = parse_command_line_arguments(["--config", "c.json", "--print-config"])
    assert (arguments.config, arguments.print_config) == ("c.json", True)


def test_settings_report_lists_sources_and_hides_the_key():
    report = json.loads(render_settings_report(Settings(api_key="secret"), ["a.json", "environment variables"]))
    assert report["sources"] == ["a.json", "environment variables"]
    assert report["settings"]["api_key"] == "***"


def test_print_config_prints_the_final_settings(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "config.json").write_text(json.dumps({"tcp_port": 7100}))
    monkeypatch.setenv("UDP_PORT", "7200")
    assert main(["--print-config"]) == 0
    settings = json.loads(capsys.readouterr().out)["settings"]
    assert (settings["tcp_port"], settings["udp_port"]) == (7100, 7200)


def test_bad_config_file_exits_with_code_2_and_a_message(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "bad.json").write_text('{"tcp_port": "seven"}')
    assert main(["--config", "bad.json", "--print-config"]) == 2
    assert "'tcp_port' must be an integer" in capsys.readouterr().err


def test_missing_config_file_exits_with_code_2(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["--config", "nope.json"]) == 2
    assert "Config file not found" in capsys.readouterr().err


def test_version_flag_prints_the_package_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert exec_server.__version__ in capsys.readouterr().out


def test_write_default_config_creates_the_file(tmp_path, capsys):
    target = tmp_path / "config.json"
    assert main(["--write-default-config", str(target)]) == 0
    assert json.loads(target.read_text())["tcp_port"] == 8001


def test_write_default_config_never_overwrites(tmp_path, capsys):
    target = tmp_path / "config.json"
    target.write_text("mine")
    assert main(["--write-default-config", str(target)]) == 2
    assert "already exists" in capsys.readouterr().err
    assert target.read_text() == "mine"


def test_protocol_schema_flag_prints_every_message_schema(capsys):
    assert main(["--print-protocol-schema"]) == 0
    schema = json.loads(capsys.readouterr().out)
    assert set(schema) == {"request", "execute_arguments", "success_response", "failure_response"}

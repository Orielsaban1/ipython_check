import asyncio
import json

import pytest

from exec_client.cli import (
    EXIT_CODE_FAILED,
    EXIT_OK,
    EXIT_REQUEST_FAILED,
    SIMPLE_COMMANDS,
    build_argument_parser,
    main,
    parse_variables,
)


def run_cli_against(server, *arguments):
    host, port = server.bound_address
    return main(["--transport", server.server_kind, "--host", host, "--port", str(port), *arguments])


# --- success --------------------------------------------------------------------


def test_variables_are_parsed_as_json_or_kept_as_text():
    assert parse_variables(["n=10", "items=[1, 2]", "name=Dana"]) == {"n": 10, "items": [1, 2], "name": "Dana"}


def test_every_simple_command_is_available_on_the_command_line():
    parser = build_argument_parser()
    for command in SIMPLE_COMMANDS:
        assert parser.parse_args([command]).command == command


@pytest.mark.anyio
@pytest.mark.integration
async def test_run_prints_output_and_exits_ok(running_tcp_server, capsys):
    exit_code = await asyncio.to_thread(run_cli_against, running_tcp_server, "run", "print('hi')\n6 * 7")
    output = capsys.readouterr()
    assert exit_code == EXIT_OK
    assert "hi" in output.out and "Out[" in output.out and "42" in output.out


@pytest.mark.anyio
@pytest.mark.integration
async def test_json_flag_prints_the_raw_result(running_udp_server, capsys):
    exit_code = await asyncio.to_thread(run_cli_against, running_udp_server, "--json", "run", "1 + 1")
    assert exit_code == EXIT_OK
    assert json.loads(capsys.readouterr().out)["result"] == "2"


@pytest.mark.anyio
@pytest.mark.integration
async def test_run_script_sends_the_file_with_variables(running_tcp_server, tmp_path, capsys):
    script = tmp_path / "job.py"
    script.write_text("total = n * 2")
    exit_code = await asyncio.to_thread(
        run_cli_against, running_tcp_server, "run-script", str(script), "--var", "n=21", "--get", "total"
    )
    assert exit_code == EXIT_OK
    assert '"total": 42' in capsys.readouterr().out


# --- failure --------------------------------------------------------------------


@pytest.mark.anyio
@pytest.mark.integration
async def test_failing_code_exits_with_code_failed(running_tcp_server, capsys):
    assert await asyncio.to_thread(run_cli_against, running_tcp_server, "run", "1 / 0") == EXIT_CODE_FAILED
    assert "ZeroDivisionError" in capsys.readouterr().err


def test_unreachable_server_exits_with_request_failed(capsys):
    assert main(["--transport", "tcp", "--port", "1", "ping"]) == EXIT_REQUEST_FAILED
    assert "cannot reach the TCP server" in capsys.readouterr().err


def test_upload_over_tcp_is_refused():
    with pytest.raises(SystemExit, match="HTTP only"):
        main(["--transport", "tcp", "upload", "file.txt"])


def test_variable_without_a_value_is_refused():
    with pytest.raises(SystemExit, match="NAME=VALUE"):
        parse_variables(["broken"])

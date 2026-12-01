"""Command line for the clients.

    exec-client run "print('hello')"                      # HTTP (default)
    exec-client --transport tcp run "my_library.add(5)"
    exec-client --transport udp ping
    exec-client run-script job.py --var n=10 --get total
    exec-client run-file examples/job.json
    exec-client upload my_library.py                       # HTTP only
    exec-client status | files | interrupt | restart | ping

(``python -m exec_client ...`` works the same when the package is on the path.)
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any, Final

from exec_client import CLIENT_BY_TRANSPORT
from exec_client.base_client import ExecClient
from exec_client.constants import DEFAULT_HOST, DEFAULT_PORT_BY_TRANSPORT, Transport
from exec_client.errors import ExecServerRequestError
from exec_client.http_client import HttpExecClient

EXIT_OK: Final = 0
EXIT_CODE_FAILED: Final = 1  # the server ran the code, and the code failed
EXIT_REQUEST_FAILED: Final = 2  # the request itself failed (server error, unreachable)

SIMPLE_COMMANDS: Final[dict[str, Callable[[ExecClient], Any]]] = {
    "status": ExecClient.kernel_status,
    "files": ExecClient.list_files,
    "interrupt": ExecClient.interrupt_kernel,
    "restart": ExecClient.restart_kernel,
    "ping": ExecClient.ping,
}


def main(argv: list[str] | None = None) -> int:
    arguments = build_argument_parser().parse_args(argv)
    transport = Transport(arguments.transport)
    port = arguments.port or DEFAULT_PORT_BY_TRANSPORT[transport]
    client = CLIENT_BY_TRANSPORT[transport](arguments.host, port, arguments.api_key)
    try:
        if arguments.command in SIMPLE_COMMANDS or arguments.command == "upload":
            print_json(run_simple_command(client, arguments))
            return EXIT_OK
        result = run_code_command(client, arguments)
    except ExecServerRequestError as error:
        print(f"server error: {error}", file=sys.stderr)
        return EXIT_REQUEST_FAILED
    except OSError as error:
        print(f"cannot reach the {transport.upper()} server at {arguments.host}:{port}: {error}", file=sys.stderr)
        return EXIT_REQUEST_FAILED
    if arguments.json:
        print_json(result)
    else:
        print_execution_result(result)
    return EXIT_OK if result["status"] == "ok" else EXIT_CODE_FAILED


def build_argument_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="exec-client", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument(
        "--transport", choices=[t.value for t in Transport], default=os.environ.get("EXEC_TRANSPORT", Transport.HTTP)
    )
    parser.add_argument("--host", default=os.environ.get("EXEC_HOST", DEFAULT_HOST))
    parser.add_argument("--port", type=int, help="defaults: http 8000, tcp 8001, udp 8002")
    parser.add_argument("--api-key", default=os.environ.get("EXEC_API_KEY"))
    parser.add_argument("--json", action="store_true", help="print the raw JSON result")
    commands = parser.add_subparsers(dest="command", required=True)
    for name, help_text in (("run", "run a code string"), ("run-script", "run a local .py file")):
        code_command = commands.add_parser(name, help=help_text)
        code_command.add_argument("source")
        code_command.add_argument("--var", action="append", default=[], metavar="NAME=VALUE")
        code_command.add_argument("--get", action="append", default=[], metavar="NAME")
        code_command.add_argument("--timeout", type=float)
    commands.add_parser("run-file", help="send a JSON job file").add_argument("job_file", type=Path)
    upload = commands.add_parser("upload", help="upload a file into the workspace (HTTP only)")
    upload.add_argument("local_file", type=Path)
    upload.add_argument("workspace_path", nargs="?")
    for name in SIMPLE_COMMANDS:
        commands.add_parser(name)
    return parser


def run_code_command(client: ExecClient, arguments: argparse.Namespace) -> dict[str, Any]:
    if arguments.command == "run-file":
        return client.execute_job(json.loads(arguments.job_file.read_text(encoding="utf-8")))
    code = Path(arguments.source).read_text(encoding="utf-8") if arguments.command == "run-script" else arguments.source
    return client.execute(
        code, variables=parse_variables(arguments.var), return_variables=arguments.get, timeout=arguments.timeout
    )


def run_simple_command(client: ExecClient, arguments: argparse.Namespace) -> Any:
    if arguments.command != "upload":
        return SIMPLE_COMMANDS[arguments.command](client)
    if not isinstance(client, HttpExecClient):
        raise SystemExit("upload works over HTTP only (use --transport http)")
    return client.upload_file(arguments.local_file, arguments.workspace_path)


def parse_variables(pairs: list[str]) -> dict[str, Any]:
    """``name=value`` pairs; values are parsed as JSON when possible, else kept as text."""
    variables: dict[str, Any] = {}
    for pair in pairs:
        name, separator, raw_value = pair.partition("=")
        if not separator:
            raise SystemExit(f"--var expects NAME=VALUE, got {pair!r}")
        try:
            variables[name] = json.loads(raw_value)
        except ValueError:
            variables[name] = raw_value
    return variables


def print_execution_result(result: dict[str, Any]) -> None:
    """Show a result the way IPython shows a cell."""
    sys.stdout.write(result.get("stdout", ""))
    sys.stderr.write(result.get("stderr", ""))
    if result.get("result") is not None:
        print(f"Out[{result.get('execution_count')}]: {result['result']}")
    if error := result.get("error"):
        print("\n".join(error["traceback"]) or f"{error['ename']}: {error['evalue']}", file=sys.stderr)
    if result.get("variables"):
        print("variables:", json.dumps(result["variables"], indent=2, ensure_ascii=False))
    for name, reason in result.get("variable_errors", {}).items():
        print(f"variable {name!r} not returned: {reason}", file=sys.stderr)
    timing = result.get("timing", {})
    waited, ran = timing.get("queued_ms", 0), timing.get("run_ms", 0)
    print(f"-- {result['status']}  (waited {waited:.0f} ms, ran {ran:.0f} ms)", file=sys.stderr)


def print_json(value: Any) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    sys.exit(main())

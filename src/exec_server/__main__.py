"""The ``exec-server`` command (also ``python -m exec_server``).

    exec-server                                  # uses ./config.json if present, then the environment
    exec-server --config my_config.json          # explicit JSON config file
    exec-server --print-config                   # show the final settings and exit
    exec-server --write-default-config config.json   # start a config file with every setting
    exec-server --print-protocol-schema          # JSON Schema of the TCP/UDP messages

Ctrl-C (SIGINT) or SIGTERM stops every server, then the kernel.
"""

from __future__ import annotations

import argparse
import json
import logging
import sys
from pathlib import Path
from typing import Final

from exec_server import __version__
from exec_server.container import describe_settings_sources, load_settings_from_all_sources
from exec_server.domain.errors import ExecServerError
from exec_server.resources import write_default_config
from exec_server.runtime import run
from exec_server.servers.socket_protocol.schemas import protocol_json_schema
from exec_server.settings import Settings

EXIT_OK: Final = 0
EXIT_ERROR: Final = 2
TRACE_LOG_LEVEL: Final = "trace"
LOG_FORMAT: Final = "%(asctime)s %(levelname)-7s %(name)s: %(message)s"
LOG_DATE_FORMAT: Final = "%Y-%m-%d %H:%M:%S"


def parse_command_line_arguments(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="exec-server", description="IPython Exec Server")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    parser.add_argument("-c", "--config", metavar="FILE", help="JSON config file (overrides $CONFIG_FILE)")
    actions = parser.add_mutually_exclusive_group()
    actions.add_argument("--print-config", action="store_true", help="print the final settings and exit")
    actions.add_argument(
        "--print-protocol-schema", action="store_true", help="print the JSON Schema of the TCP/UDP messages and exit"
    )
    actions.add_argument(
        "--write-default-config",
        metavar="FILE",
        type=Path,
        help="write a config file with every setting at its default, then exit",
    )
    return parser.parse_args(argv)


def configure_logging(log_level: str) -> None:
    level = logging.DEBUG if log_level == TRACE_LOG_LEVEL else log_level.upper()
    logging.basicConfig(level=level, format=LOG_FORMAT, datefmt=LOG_DATE_FORMAT)


def render_settings_report(settings: Settings, source_descriptions: list[str]) -> str:
    return json.dumps({"sources": source_descriptions, "settings": settings.to_public_dict()}, indent=2)


def main(argv: list[str] | None = None) -> int:
    arguments = parse_command_line_arguments(argv)
    try:
        if arguments.print_protocol_schema:
            print(json.dumps(protocol_json_schema(), indent=2))
            return EXIT_OK
        if arguments.write_default_config:
            print(f"wrote {write_default_config(arguments.write_default_config)}")
            return EXIT_OK
        settings = load_settings_from_all_sources(arguments.config)
        if arguments.print_config:
            print(render_settings_report(settings, describe_settings_sources(arguments.config)))
            return EXIT_OK
        configure_logging(settings.log_level)
        run(settings)
    except (ExecServerError, FileExistsError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return EXIT_ERROR
    except KeyboardInterrupt:
        return EXIT_OK
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())

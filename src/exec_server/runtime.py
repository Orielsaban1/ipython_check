"""Run the server from your own code - the same thing ``exec-server`` does on the command line.

import exec_server

exec_server.run()                                   # settings from ./config.json + environment

settings = exec_server.Settings(enabled_servers=("tcp",), tcp_port=9001)
exec_server.run(settings)                           # blocks until Ctrl-C / SIGTERM

await exec_server.serve(settings, shutdown_requested=my_event)   # inside your own event loop
"""

from __future__ import annotations

import asyncio

from exec_server.container import build_application_services, build_enabled_servers, load_settings_from_all_sources
from exec_server.servers.multi_server_runner import MultiServerRunner
from exec_server.services.application_services import ApplicationServices
from exec_server.settings import Settings
from exec_server.utils import create_shutdown_event_on_signals


async def serve(
    settings: Settings,
    shutdown_requested: asyncio.Event | None = None,
    application_services: ApplicationServices | None = None,
) -> None:
    """Start the kernel and every enabled server; return after ``shutdown_requested`` is set.

    Without an event, SIGINT and SIGTERM request the shutdown. Pass
    ``application_services`` to run the servers around services you wired yourself.
    Raises ``KernelUnavailableError``, ``ServerBindError`` or ``WorkspaceUnavailableError``.
    """
    services = application_services or build_application_services(settings)
    servers = build_enabled_servers(settings, services)
    if shutdown_requested is None:
        shutdown_requested = create_shutdown_event_on_signals()
    await MultiServerRunner(services, servers).run_until_shutdown(shutdown_requested)


def run(settings: Settings | None = None) -> None:
    """Blocking version of ``serve`` with signal handling; settings default to config file + environment."""
    asyncio.run(serve(settings or load_settings_from_all_sources()))

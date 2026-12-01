"""Runs several servers at once around one set of shared services.

Start the services (the kernel), then every server; wait until a shutdown is
requested or any server stops by itself; stop the servers in reverse order,
then the services. If a server can't start, the ones already started are
stopped again and the error is raised.
"""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Sequence
from typing import Final

from exec_server.servers.socket_server import SocketServer
from exec_server.servers.utils import stop_servers_quietly
from exec_server.services.application_services import ApplicationServices

logger = logging.getLogger(__name__)

SHUTDOWN_WAITER_NAME: Final = "shutdown"


class MultiServerRunner:
    def __init__(self, application_services: ApplicationServices, servers: Sequence[SocketServer]) -> None:
        self._application_services = application_services
        self._servers = tuple(servers)

    async def run_until_shutdown(self, shutdown_requested: asyncio.Event) -> None:
        """Serve until ``shutdown_requested`` is set. Raises ``KernelUnavailableError`` / ``ServerBindError``."""
        await self._application_services.start_all_services()
        started_servers: list[SocketServer] = []
        try:
            for server in self._servers:
                await server.start_serving()
                started_servers.append(server)
            await self._wait_for_shutdown_or_a_server_closing(shutdown_requested)
        finally:
            await stop_servers_quietly(reversed(started_servers))
            await self._application_services.stop_all_services()

    async def _wait_for_shutdown_or_a_server_closing(self, shutdown_requested: asyncio.Event) -> None:
        waiters: list[asyncio.Task[object]] = [
            asyncio.create_task(shutdown_requested.wait(), name=SHUTDOWN_WAITER_NAME)
        ]
        for server in self._servers:
            waiters.append(asyncio.create_task(server.wait_until_closed(), name=server.server_kind))
        done, pending = await asyncio.wait(waiters, return_when=asyncio.FIRST_COMPLETED)
        for waiter in pending:
            waiter.cancel()
        reason = next(iter(done)).get_name()
        if reason == SHUTDOWN_WAITER_NAME:
            logger.info("Shutdown requested; stopping all servers")
        else:
            logger.warning("The %s server stopped by itself; stopping the others", reason.upper())

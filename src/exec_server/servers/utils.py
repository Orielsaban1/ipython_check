"""Stateless helpers for running a group of servers."""

from __future__ import annotations

import logging
from collections.abc import Iterable

from exec_server.servers.socket_server import SocketServer

logger = logging.getLogger(__name__)


async def stop_servers_quietly(servers: Iterable[SocketServer]) -> None:
    """Stop every server in order; a failure is logged and the others are still stopped."""
    for server in servers:
        try:
            await server.stop_serving()
        except Exception:
            logger.exception("Error while stopping the %s server", server.server_kind.value.upper())

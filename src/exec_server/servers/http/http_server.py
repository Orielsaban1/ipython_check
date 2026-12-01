"""``HttpServer`` - the FastAPI app served by uvicorn, as a ``SocketServer`` child.

We open the listening socket ourselves, so a busy port becomes a clean
``ServerBindError`` instead of uvicorn exiting the process. The app does not
start the kernel: ``MultiServerRunner`` starts the shared services once for all servers.
"""

from __future__ import annotations

import asyncio
import socket

import uvicorn
from fastapi import FastAPI

from exec_server.domain.server_kind import ServerKind
from exec_server.servers.http.constants import GRACEFUL_SHUTDOWN_SECONDS, STARTUP_POLL_SECONDS
from exec_server.servers.http.utils import socket_family_for_host
from exec_server.servers.socket_server import SocketAddress, SocketServer


class HttpServer(SocketServer):
    def __init__(self, bind_host: str, requested_port: int, http_app: FastAPI, log_level: str = "info") -> None:
        super().__init__(bind_host, requested_port)
        self._http_app = http_app
        self._log_level = log_level
        self._uvicorn_server: uvicorn.Server | None = None
        self._serving_task: asyncio.Task[None] | None = None

    @property
    def server_kind(self) -> ServerKind:
        return ServerKind.HTTP

    async def _open_listening_socket(self, bind_host: str, requested_port: int) -> SocketAddress:
        listening_socket = socket.create_server((bind_host, requested_port), family=socket_family_for_host(bind_host))
        self._uvicorn_server = uvicorn.Server(
            uvicorn.Config(
                self._http_app,
                lifespan="off",  # the shared services are started by MultiServerRunner
                log_level=self._log_level,
                proxy_headers=True,
                timeout_graceful_shutdown=GRACEFUL_SHUTDOWN_SECONDS,
            )
        )
        self._serving_task = asyncio.create_task(self._uvicorn_server.serve(sockets=[listening_socket]))
        self._serving_task.add_done_callback(lambda _: self._report_closed_by_itself())
        await self._wait_until_uvicorn_started(listening_socket)
        host, port = listening_socket.getsockname()[:2]
        return str(host), int(port)

    async def _close_listening_socket(self) -> None:
        if self._uvicorn_server is not None:
            self._uvicorn_server.should_exit = True
        if self._serving_task is not None:
            await self._serving_task
        self._uvicorn_server = self._serving_task = None

    async def _wait_until_uvicorn_started(self, listening_socket: socket.socket) -> None:
        assert self._uvicorn_server is not None and self._serving_task is not None
        while not self._uvicorn_server.started:
            if self._serving_task.done():
                listening_socket.close()
                raise OSError("uvicorn stopped while starting")
            await asyncio.sleep(STARTUP_POLL_SECONDS)

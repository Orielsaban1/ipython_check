"""``BackgroundServerThread`` - runs servers and their services in a thread with its own event loop.

``MultiServerRunner`` needs a running event loop; this class gives it one in a
background thread, so ordinary blocking code can start servers, keep working,
and stop them later. Used by ``ExecServer`` and by the integration tests.
"""

from __future__ import annotations

import asyncio
import contextlib
import threading
from collections.abc import Awaitable, Callable, Sequence
from typing import Final, TypeVar

from exec_server.servers.multi_server_runner import MultiServerRunner
from exec_server.servers.socket_server import SocketServer
from exec_server.services.application_services import ApplicationServices

ResultT = TypeVar("ResultT")

DEFAULT_START_TIMEOUT_SECONDS: Final = 120.0
DEFAULT_STOP_TIMEOUT_SECONDS: Final = 60.0
READY_CHECK_INTERVAL_SECONDS: Final = 0.05
THREAD_NAME: Final = "exec-server"


class BackgroundServerThread:
    def __init__(self, application_services: ApplicationServices, servers: Sequence[SocketServer]) -> None:
        self._services = application_services
        self._servers = tuple(servers)
        self._thread: threading.Thread | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._shutdown_requested: asyncio.Event | None = None
        self._started_or_failed = threading.Event()
        self._startup_error: BaseException | None = None

    # -------------------------------------------------------------- control --
    def start(self, timeout_seconds: float = DEFAULT_START_TIMEOUT_SECONDS) -> None:
        """Return once every server listens. Raises the startup error, or ``TimeoutError``."""
        if self._thread is not None:
            raise RuntimeError("this server was already started; create a new one to start again")
        self._thread = threading.Thread(target=self._run_event_loop, daemon=True, name=THREAD_NAME)
        self._thread.start()
        if not self._started_or_failed.wait(timeout_seconds):
            self.stop()
            raise TimeoutError(f"the server did not start within {timeout_seconds} s")
        if self._startup_error is not None:
            self._thread.join()
            raise self._startup_error

    def stop(self, timeout_seconds: float = DEFAULT_STOP_TIMEOUT_SECONDS) -> None:
        """Stop the servers, then the services. Safe to call more than once, or before ``start``."""
        loop, shutdown_requested = self._loop, self._shutdown_requested
        if loop is not None and shutdown_requested is not None:
            with contextlib.suppress(RuntimeError):  # the loop is already closed: nothing left to stop
                loop.call_soon_threadsafe(shutdown_requested.set)
        self.wait(timeout_seconds)

    def wait(self, timeout_seconds: float | None = None) -> None:
        """Block until the servers stop."""
        if self._thread is not None:
            self._thread.join(timeout_seconds)

    def run_on_server_loop(self, work: Callable[[ApplicationServices], Awaitable[ResultT]]) -> ResultT:
        """Run ``work(services)`` on the server's event loop - where the kernel lives - and return its result."""
        if self._loop is None or not self.is_running:
            raise RuntimeError("the server is not running; call start() first")
        if threading.current_thread() is self._thread:
            raise RuntimeError("call this from your own thread, not from the server's thread")
        return asyncio.run_coroutine_threadsafe(self._run_work(work), self._loop).result()

    # --------------------------------------------------------------- status --
    @property
    def is_running(self) -> bool:
        thread_alive = self._thread is not None and self._thread.is_alive()
        return thread_alive and all(server.is_serving for server in self._servers)

    # ----------------------------------------------------------- the thread --
    async def _run_work(self, work: Callable[[ApplicationServices], Awaitable[ResultT]]) -> ResultT:
        return await work(self._services)

    def _run_event_loop(self) -> None:
        try:
            asyncio.run(self._serve_until_shutdown())
        except BaseException as error:
            self._startup_error = error
        finally:
            self._started_or_failed.set()  # also wakes start() when startup failed

    async def _serve_until_shutdown(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._shutdown_requested = asyncio.Event()
        runner = MultiServerRunner(self._services, self._servers)
        running = asyncio.create_task(runner.run_until_shutdown(self._shutdown_requested))
        while not running.done() and not all(server.is_serving for server in self._servers):
            await asyncio.sleep(READY_CHECK_INTERVAL_SECONDS)
        if not running.done():
            self._started_or_failed.set()
        await running

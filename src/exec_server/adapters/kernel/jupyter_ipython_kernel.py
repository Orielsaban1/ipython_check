"""A real IPython kernel driven through jupyter_client (implements the ``Kernel`` port)."""

from __future__ import annotations

import asyncio
import logging
import queue
from pathlib import Path
from typing import Any, Final

from jupyter_client.asynchronous.client import AsyncKernelClient
from jupyter_client.kernelspec import NoSuchKernel
from jupyter_client.manager import AsyncKernelManager

from exec_server.adapters.kernel import jupyter_messages as message
from exec_server.adapters.kernel.utils import (
    copy_output_to_collector,
    is_idle_status,
    no_reply_content,
    parent_message_id,
    to_cell_reply,
)
from exec_server.domain.errors import ExecutionTimeoutError, KernelDiedError, KernelUnavailableError
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.kernel_cell import KernelCellReply, KernelCellRequest

logger = logging.getLogger(__name__)

DEFAULT_ALIVE_CHECK_SECONDS: Final = 1.0  # how often a waiting call checks the process still lives
MINIMUM_REPLY_WAIT_SECONDS: Final = 5.0  # the execute_reply may trail the "idle" status a little
NOT_RUNNING_MESSAGE: Final = "The kernel is not running"


class JupyterIPythonKernel:
    def __init__(
        self,
        kernel_name: str,
        working_directory: Path,
        startup_timeout_seconds: float,
        alive_check_seconds: float = DEFAULT_ALIVE_CHECK_SECONDS,
    ) -> None:
        self._kernel_name = kernel_name
        self._working_directory = working_directory
        self._startup_timeout_seconds = startup_timeout_seconds
        self._alive_check_seconds = alive_check_seconds
        self._kernel_manager: AsyncKernelManager | None = None
        self._kernel_client: AsyncKernelClient | None = None

    # --------------------------------------------- KernelProcessController --
    async def start_kernel(self) -> None:
        try:
            manager = AsyncKernelManager(kernel_name=self._kernel_name)
            await manager.start_kernel(cwd=str(self._working_directory))
        except NoSuchKernel as exc:
            raise KernelUnavailableError(f"No kernel named {self._kernel_name!r} is installed") from exc
        except (OSError, RuntimeError) as exc:
            raise KernelUnavailableError(f"Could not start kernel {self._kernel_name!r}: {exc}") from exc
        self._kernel_manager = manager
        await self._connect_client()
        logger.info("IPython kernel %r started in %s", self._kernel_name, self._working_directory)

    async def stop_kernel(self) -> None:
        self._disconnect_client()
        if self._kernel_manager is None:
            return
        manager, self._kernel_manager = self._kernel_manager, None
        try:
            await manager.shutdown_kernel(now=True)
        except Exception:  # best effort while shutting down
            logger.exception("Error while shutting the kernel down")

    async def restart_kernel(self) -> None:
        manager = self._require_kernel_manager()
        self._disconnect_client()
        try:
            await manager.restart_kernel(now=True)
        except (OSError, RuntimeError) as exc:
            raise KernelUnavailableError(f"Could not restart kernel: {exc}") from exc
        await self._connect_client()

    async def interrupt_kernel(self) -> None:
        await self._require_kernel_manager().interrupt_kernel()

    async def is_kernel_alive(self) -> bool:
        return self._kernel_manager is not None and bool(await self._kernel_manager.is_alive())

    # ---------------------------------------------------- KernelCodeRunner --
    async def run_cell(
        self, cell_request: KernelCellRequest, output_collector: ExecutionOutputCollector
    ) -> KernelCellReply:
        client = self._require_kernel_client()
        loop = asyncio.get_running_loop()
        deadline = loop.time() + cell_request.timeout_seconds
        message_id = client.execute(
            cell_request.code,
            silent=cell_request.silent,
            store_history=not cell_request.silent,
            user_expressions=dict(cell_request.expressions_to_evaluate),
            allow_stdin=False,
            stop_on_error=True,
        )
        await self._collect_output_until_idle(client, message_id, deadline, output_collector)
        reply_wait_seconds = max(deadline - loop.time(), MINIMUM_REPLY_WAIT_SECONDS)
        return to_cell_reply(await self._wait_for_execute_reply(client, message_id, reply_wait_seconds))

    async def wait_until_kernel_idle(self, grace_seconds: float) -> bool:
        empty_cell = KernelCellRequest(code="", timeout_seconds=grace_seconds, silent=True)
        try:
            await self.run_cell(empty_cell, ExecutionOutputCollector(maximum_characters=1))
        except (ExecutionTimeoutError, KernelDiedError):
            return False
        return True

    # ------------------------------------------------------------ helpers --
    async def _collect_output_until_idle(
        self, client: AsyncKernelClient, message_id: str, deadline: float, output_collector: ExecutionOutputCollector
    ) -> None:
        """Read IOPub until this cell reports "idle", copying its output into the collector."""
        loop = asyncio.get_running_loop()
        while True:
            seconds_left = deadline - loop.time()
            if seconds_left <= 0:
                raise ExecutionTimeoutError("Execution timed out")
            try:
                iopub = await client.get_iopub_msg(timeout=min(seconds_left, self._alive_check_seconds))
            except (queue.Empty, TimeoutError):
                if not await self.is_kernel_alive():
                    raise KernelDiedError("The kernel process died") from None
                continue
            if parent_message_id(iopub) != message_id:
                continue  # leftover from an earlier, interrupted cell
            message_type, content = iopub[message.MESSAGE_TYPE], iopub[message.CONTENT]
            if is_idle_status(message_type, content):
                return
            copy_output_to_collector(message_type, content, output_collector)

    async def _wait_for_execute_reply(
        self, client: AsyncKernelClient, message_id: str, timeout_seconds: float
    ) -> dict[str, Any]:
        loop = asyncio.get_running_loop()
        deadline = loop.time() + timeout_seconds
        while (seconds_left := deadline - loop.time()) > 0:
            try:
                shell = await client.get_shell_msg(timeout=seconds_left)
            except (queue.Empty, TimeoutError):
                break
            if parent_message_id(shell) == message_id:
                content: dict[str, Any] = shell[message.CONTENT]
                return content
        return no_reply_content()

    async def _connect_client(self) -> None:
        client = self._require_kernel_manager().client()
        client.start_channels()
        try:
            await client.wait_for_ready(timeout=self._startup_timeout_seconds)
        except RuntimeError as exc:
            client.stop_channels()
            raise KernelUnavailableError(f"Kernel did not become ready: {exc}") from exc
        self._kernel_client = client

    def _disconnect_client(self) -> None:
        if self._kernel_client is not None:
            self._kernel_client.stop_channels()
            self._kernel_client = None

    def _require_kernel_manager(self) -> AsyncKernelManager:
        if self._kernel_manager is None:
            raise KernelUnavailableError(NOT_RUNNING_MESSAGE)
        return self._kernel_manager

    def _require_kernel_client(self) -> AsyncKernelClient:
        if self._kernel_client is None:
            raise KernelUnavailableError(NOT_RUNNING_MESSAGE)
        return self._kernel_client

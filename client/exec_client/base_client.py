"""``ExecClient`` - what every client can do. Children only decide how a command travels."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any

from exec_client.constants import DEFAULT_TIMEOUT_SECONDS, Command, JobField


class ExecClient(ABC):
    def __init__(
        self, host: str, port: int, api_key: str | None = None, timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS
    ) -> None:
        self.host = host
        self.port = port
        self.api_key = api_key
        self.timeout_seconds = timeout_seconds

    # ------------------------------------------------------------- commands --
    def execute(
        self,
        code: str,
        *,
        variables: dict[str, Any] | None = None,
        return_variables: list[str] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Run ``code``; returns once it - and every request in line before it - has finished."""
        return self.execute_job(build_job(code, variables, return_variables, timeout))

    def execute_job(self, job: dict[str, Any]) -> dict[str, Any]:
        """Run a job dict with the fields code / variables / return_variables / timeout."""
        result: dict[str, Any] = self._send_command(Command.EXECUTE, job)
        return result

    def ping(self) -> dict[str, Any]:
        return dict(self._send_command(Command.PING, {}))

    def kernel_status(self) -> dict[str, Any]:
        return dict(self._send_command(Command.KERNEL_STATUS, {}))

    def interrupt_kernel(self) -> dict[str, Any]:
        return dict(self._send_command(Command.INTERRUPT_KERNEL, {}))

    def restart_kernel(self) -> dict[str, Any]:
        return dict(self._send_command(Command.RESTART_KERNEL, {}))

    def list_files(self) -> list[dict[str, Any]]:
        return list(self._send_command(Command.LIST_FILES, {}))

    def show_settings(self) -> dict[str, Any]:
        return dict(self._send_command(Command.SHOW_SETTINGS, {}))

    # ------------------------------------------------------------ transport --
    @abstractmethod
    def _send_command(self, command: Command, arguments: dict[str, Any]) -> Any:
        """Deliver one command and return its result, or raise ``ExecServerRequestError``."""


def build_job(
    code: str,
    variables: dict[str, Any] | None = None,
    return_variables: list[str] | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """The JSON job for ``code``, leaving out the options that were not given."""
    job: dict[str, Any] = {JobField.CODE: code}
    if variables:
        job[JobField.VARIABLES] = variables
    if return_variables:
        job[JobField.RETURN_VARIABLES] = return_variables
    if timeout is not None:
        job[JobField.TIMEOUT] = timeout
    return job

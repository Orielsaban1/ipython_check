"""What each command does - one small function per command.

To add a command: add it to ``Command``, write a function with the
``CommandHandler`` signature, and register it in ``COMMAND_HANDLERS``.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Mapping
from typing import Any, Final

from exec_server.servers.shared.json_schemas import (
    ExecuteResponseBody,
    KernelStatusBody,
    MessageBody,
    SettingsBody,
    WorkspaceFileBody,
)
from exec_server.servers.socket_protocol.constants import Command
from exec_server.servers.socket_protocol.utils import as_json_data, parse_execute_arguments
from exec_server.services.application_services import ApplicationServices

#: (services, the command's arguments, request id) -> JSON-ready result
CommandHandler = Callable[[ApplicationServices, Mapping[str, Any], str], Awaitable[Any]]


async def ping_server(services: ApplicationServices, arguments: Mapping[str, Any], request_id: str) -> Any:
    return as_json_data(MessageBody(message="pong"))


async def execute_code(services: ApplicationServices, arguments: Mapping[str, Any], request_id: str) -> Any:
    job = parse_execute_arguments(arguments).to_code_execution_job()
    result = await services.code_executor.run_code_on_kernel(job, request_id)
    return as_json_data(ExecuteResponseBody.from_execution_result(result))


async def get_kernel_status(services: ApplicationServices, arguments: Mapping[str, Any], request_id: str) -> Any:
    return as_json_data(KernelStatusBody.from_status_report(await services.kernel_manager.get_kernel_status()))


async def interrupt_kernel(services: ApplicationServices, arguments: Mapping[str, Any], request_id: str) -> Any:
    await services.kernel_manager.interrupt_running_code()
    return as_json_data(MessageBody(message="interrupt sent"))


async def restart_kernel(services: ApplicationServices, arguments: Mapping[str, Any], request_id: str) -> Any:
    await services.kernel_manager.restart_kernel_when_idle()
    return as_json_data(MessageBody(message="kernel restarted"))


async def list_workspace_files(services: ApplicationServices, arguments: Mapping[str, Any], request_id: str) -> Any:
    return [as_json_data(WorkspaceFileBody.from_stored_file(f)) for f in await services.file_manager.list_files()]


async def show_settings(services: ApplicationServices, arguments: Mapping[str, Any], request_id: str) -> Any:
    return as_json_data(SettingsBody(settings=services.settings.to_public_dict()))


COMMAND_HANDLERS: Final[Mapping[str, CommandHandler]] = {
    Command.PING: ping_server,
    Command.EXECUTE: execute_code,
    Command.KERNEL_STATUS: get_kernel_status,
    Command.INTERRUPT_KERNEL: interrupt_kernel,
    Command.RESTART_KERNEL: restart_kernel,
    Command.LIST_FILES: list_workspace_files,
    Command.SHOW_SETTINGS: show_settings,
}

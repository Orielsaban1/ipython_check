"""Composition root: the only module that names concrete adapter and server classes.

To swap an implementation (a remote kernel, S3 storage ...), write a class that
satisfies the interface and change the one line that builds it here. To add a
kind of server, subclass ``SocketServer`` and register a builder in ``SERVER_BUILDERS``.
"""

from __future__ import annotations

import os
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Final

from exec_server.adapters.clock.system_clock import SystemClock
from exec_server.adapters.queue.fifo_kernel_access_queue import FifoKernelAccessQueue
from exec_server.adapters.settings.environment_settings_source import EnvironmentVariablesSettingsSource
from exec_server.adapters.settings.json_file_settings_source import JsonFileSettingsSource
from exec_server.adapters.storage.local_disk_workspace_storage import LocalDiskWorkspaceStorage
from exec_server.domain.kernel_startup_plan import KernelStartupPlan
from exec_server.domain.kernel_usage_statistics import KernelUsageStatistics
from exec_server.domain.server_kind import ServerKind
from exec_server.interfaces.clock import Clock
from exec_server.interfaces.settings_source import SettingsSource
from exec_server.servers.socket_protocol.dispatcher import SocketRequestDispatcher
from exec_server.servers.socket_server import SocketServer
from exec_server.servers.tcp.tcp_server import TcpServer
from exec_server.servers.udp.udp_server import UdpServer
from exec_server.services.application_services import ApplicationServices
from exec_server.services.kernel_code_executor import KernelCodeExecutor
from exec_server.services.kernel_lifecycle_manager import KernelLifecycleManager
from exec_server.services.workspace_file_manager import WorkspaceFileManager
from exec_server.settings import Settings, merge_settings_sources
from exec_server.utils import ensure_writable_folder

CONFIG_FILE_ENVIRONMENT_VARIABLE: Final = "CONFIG_FILE"
DEFAULT_CONFIG_FILE_NAME: Final = "config.json"


# --------------------------------------------------------------------------- #
# Settings
# --------------------------------------------------------------------------- #
def build_settings_sources(
    cli_config_path: str | None = None,
    environment: Mapping[str, str] | None = None,
    working_directory: Path | None = None,
) -> list[SettingsSource]:
    """The sources, lowest priority first: the JSON file, then the environment.

    The JSON file is ``cli_config_path``, else ``$CONFIG_FILE`` (both must
    exist), else ``./config.json`` if it is there.
    """
    environment = os.environ if environment is None else environment
    working_directory = working_directory or Path.cwd()
    explicit_path = cli_config_path or environment.get(CONFIG_FILE_ENVIRONMENT_VARIABLE, "").strip()
    if explicit_path:
        json_file = working_directory / Path(explicit_path).expanduser()
        json_source = JsonFileSettingsSource(json_file, file_is_required=True)
    else:
        json_source = JsonFileSettingsSource(working_directory / DEFAULT_CONFIG_FILE_NAME, file_is_required=False)
    return [json_source, EnvironmentVariablesSettingsSource(environment)]


def load_settings_from_all_sources(
    cli_config_path: str | None = None,
    environment: Mapping[str, str] | None = None,
    working_directory: Path | None = None,
) -> Settings:
    """Defaults <- JSON file <- environment. Raises ``ConfigError``."""
    return merge_settings_sources(build_settings_sources(cli_config_path, environment, working_directory))


def describe_settings_sources(
    cli_config_path: str | None = None, environment: Mapping[str, str] | None = None
) -> list[str]:
    """Readable list of where the settings come from (for ``--print-config``)."""
    return [source.describe_source() for source in build_settings_sources(cli_config_path, environment)]


# --------------------------------------------------------------------------- #
# Services
# --------------------------------------------------------------------------- #
def build_application_services(settings: Settings, clock: Clock | None = None) -> ApplicationServices:
    """Wire the real adapters into the services. Raises ``WorkspaceUnavailableError``."""
    from exec_server.adapters.kernel.jupyter_ipython_kernel import JupyterIPythonKernel  # needs jupyter_client

    ensure_writable_folder(settings.workspace_dir)
    clock = clock or SystemClock()
    usage_statistics = KernelUsageStatistics()
    kernel = JupyterIPythonKernel(settings.kernel_name, settings.workspace_dir, settings.kernel_startup_timeout)
    access_queue = FifoKernelAccessQueue(settings.max_queue_size, settings.queue_timeout)
    kernel_manager = KernelLifecycleManager(
        kernel, access_queue, clock, usage_statistics, build_kernel_startup_plan(settings)
    )
    code_executor = KernelCodeExecutor(
        kernel, access_queue, kernel_manager, clock, usage_statistics, settings.build_execution_limits()
    )
    storage = LocalDiskWorkspaceStorage(settings.workspace_dir)
    file_manager = WorkspaceFileManager(storage, settings.maximum_upload_bytes)
    return ApplicationServices(settings, code_executor, kernel_manager, file_manager)


def build_kernel_startup_plan(settings: Settings) -> KernelStartupPlan:
    return KernelStartupPlan(
        workspace_directory=str(settings.workspace_dir),
        enable_autoreload=settings.kernel_autoreload,
        preloaded_module_names=settings.kernel_preload_modules,
        extra_startup_code=settings.kernel_startup_code,
        timeout_seconds=settings.kernel_startup_timeout,
    )


# --------------------------------------------------------------------------- #
# Servers
# --------------------------------------------------------------------------- #
ServerBuilder = Callable[[Settings, ApplicationServices, SocketRequestDispatcher], SocketServer]


def build_http_server(settings: Settings, services: ApplicationServices, _: SocketRequestDispatcher) -> SocketServer:
    from exec_server.servers.http import HttpServer, create_http_app  # needs FastAPI + uvicorn

    return HttpServer(settings.bind_host, settings.http_port, create_http_app(services), settings.log_level)


def build_tcp_server(settings: Settings, _: ApplicationServices, dispatcher: SocketRequestDispatcher) -> SocketServer:
    return TcpServer(settings.bind_host, settings.tcp_port, dispatcher, settings.maximum_socket_message_bytes)


def build_udp_server(settings: Settings, _: ApplicationServices, dispatcher: SocketRequestDispatcher) -> SocketServer:
    return UdpServer(settings.bind_host, settings.udp_port, dispatcher)


SERVER_BUILDERS: Final[Mapping[ServerKind, ServerBuilder]] = {
    ServerKind.HTTP: build_http_server,
    ServerKind.TCP: build_tcp_server,
    ServerKind.UDP: build_udp_server,
}


def build_enabled_servers(settings: Settings, services: ApplicationServices) -> list[SocketServer]:
    """One server per kind in ``settings.enabled_servers`` (duplicates ignored, order kept)."""
    dispatcher = SocketRequestDispatcher(services)
    enabled_kinds = dict.fromkeys(ServerKind(name) for name in settings.enabled_servers)
    return [SERVER_BUILDERS[kind](settings, services, dispatcher) for kind in enabled_kinds]

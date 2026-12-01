"""IPython Exec Server - run Python code from many clients in one shared IPython kernel,
over HTTP, TCP and UDP.

Public API (everything else is internal and may change between minor versions)::

    import exec_server

    exec_server.run()                                     # the same as the `exec-server` command

    server = exec_server.ExecServer("tcp", port=9001)     # one server + its own kernel, in the background
    server.start()
    server.stop()
    settings = exec_server.load_settings_from_all_sources("config.json")
    await exec_server.serve(settings, shutdown_requested=event)

Extension points: ``SocketServer`` (new transports), the Protocols in
``exec_server.interfaces`` (new kernels, storage, settings sources).

The names below are loaded on first use (PEP 562), so ``import exec_server`` is
instant and pulls in no third-party package until you need one.
"""

from __future__ import annotations

import importlib
import logging
from typing import TYPE_CHECKING, Any

__version__ = "3.3.0"

# A library never configures logging for its user; it only stays silent unless asked.
logging.getLogger(__name__).addHandler(logging.NullHandler())

PUBLIC_API: dict[str, str] = {
    "ApplicationServices": "exec_server.services.application_services",
    "ConfigError": "exec_server.domain.errors",
    "ExecServer": "exec_server.embedded_server",
    "ExecServerError": "exec_server.domain.errors",
    "KernelUnavailableError": "exec_server.domain.errors",
    "MultiServerRunner": "exec_server.servers.multi_server_runner",
    "ServerBindError": "exec_server.domain.errors",
    "ServerKind": "exec_server.domain.server_kind",
    "Settings": "exec_server.settings",
    "SocketServer": "exec_server.servers.socket_server",
    "WorkspaceUnavailableError": "exec_server.domain.errors",
    "build_application_services": "exec_server.container",
    "build_enabled_servers": "exec_server.container",
    "load_settings_from_all_sources": "exec_server.container",
    "run": "exec_server.runtime",
    "serve": "exec_server.runtime",
}

__all__ = [
    "ApplicationServices",
    "ConfigError",
    "ExecServer",
    "ExecServerError",
    "KernelUnavailableError",
    "MultiServerRunner",
    "ServerBindError",
    "ServerKind",
    "Settings",
    "SocketServer",
    "WorkspaceUnavailableError",
    "__version__",
    "build_application_services",
    "build_enabled_servers",
    "load_settings_from_all_sources",
    "run",
    "serve",
]


def __getattr__(name: str) -> Any:
    if name not in PUBLIC_API:
        raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
    value = getattr(importlib.import_module(PUBLIC_API[name]), name)
    globals()[name] = value  # later look-ups skip __getattr__
    return value


def __dir__() -> list[str]:
    return sorted(__all__)


if TYPE_CHECKING:  # what type checkers and IDEs see
    from exec_server.container import (
        build_application_services,
        build_enabled_servers,
        load_settings_from_all_sources,
    )
    from exec_server.domain.errors import (
        ConfigError,
        ExecServerError,
        KernelUnavailableError,
        ServerBindError,
        WorkspaceUnavailableError,
    )
    from exec_server.domain.server_kind import ServerKind
    from exec_server.embedded_server import ExecServer
    from exec_server.runtime import run, serve
    from exec_server.servers.multi_server_runner import MultiServerRunner
    from exec_server.servers.socket_server import SocketServer
    from exec_server.services.application_services import ApplicationServices
    from exec_server.settings import Settings

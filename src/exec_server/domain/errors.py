"""Domain exceptions.

Adapters and servers translate library exceptions (jupyter_client, OSError,
json, pydantic ...) into these, so services never see a raw third-party error.
"""

from __future__ import annotations


class ExecServerError(Exception):
    """Base class for every error this application raises on purpose."""


# --- Client input ------------------------------------------------------------
class InvalidJobError(ExecServerError):
    """The execution job is malformed (empty code, bad names, too long ...)."""


class InvalidRequestMessageError(ExecServerError):
    """A TCP/UDP request is not valid JSON or has the wrong shape."""


class UnknownCommandError(ExecServerError):
    """A TCP/UDP request names a command the server does not have."""


class AuthenticationError(ExecServerError):
    """The request did not carry the right API key."""


class UnsafePathError(ExecServerError):
    """A file path would escape the workspace or is not a valid relative path."""


class FileTooLargeError(ExecServerError):
    """An uploaded file is bigger than the configured limit."""


class WorkspaceFileNotFoundError(ExecServerError):
    """The requested file does not exist in the workspace."""


# --- Capacity ----------------------------------------------------------------
class QueueFullError(ExecServerError):
    """Too many requests are already waiting for the kernel."""


class QueueTimeoutError(ExecServerError):
    """A request waited too long for its turn on the kernel."""


class ResponseTooLargeError(ExecServerError):
    """A response does not fit the transport (e.g. a UDP datagram)."""


# --- Kernel ------------------------------------------------------------------
class KernelUnavailableError(ExecServerError):
    """The kernel is not running or could not be started."""


class KernelDiedError(ExecServerError):
    """The kernel process died while running code."""


class ExecutionTimeoutError(ExecServerError):
    """Code ran longer than its timeout."""


# --- Resources and configuration ---------------------------------------------
class WorkspaceUnavailableError(ExecServerError):
    """The workspace folder cannot be read or written."""


class ServerBindError(ExecServerError):
    """A server could not listen on its address (e.g. the port is in use)."""


class ConfigError(ExecServerError):
    """A settings source contains an invalid value."""

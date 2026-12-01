"""Domain errors -> HTTP status codes, in one table shared by all servers.

The HTTP server answers with them; TCP and UDP put them in ``error.status``.
Adding a domain error means adding one line here.
"""

from __future__ import annotations

from http import HTTPStatus
from typing import Final

from exec_server.domain.errors import (
    AuthenticationError,
    ConfigError,
    ExecServerError,
    FileTooLargeError,
    InvalidJobError,
    InvalidRequestMessageError,
    KernelUnavailableError,
    QueueFullError,
    QueueTimeoutError,
    ResponseTooLargeError,
    UnknownCommandError,
    UnsafePathError,
    WorkspaceFileNotFoundError,
    WorkspaceUnavailableError,
)

STATUS_BY_ERROR_TYPE: Final[dict[type[ExecServerError], HTTPStatus]] = {
    InvalidRequestMessageError: HTTPStatus.BAD_REQUEST,
    UnknownCommandError: HTTPStatus.BAD_REQUEST,
    UnsafePathError: HTTPStatus.BAD_REQUEST,
    AuthenticationError: HTTPStatus.UNAUTHORIZED,
    WorkspaceFileNotFoundError: HTTPStatus.NOT_FOUND,
    FileTooLargeError: HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
    ResponseTooLargeError: HTTPStatus.REQUEST_ENTITY_TOO_LARGE,
    InvalidJobError: HTTPStatus.UNPROCESSABLE_ENTITY,
    QueueFullError: HTTPStatus.SERVICE_UNAVAILABLE,
    QueueTimeoutError: HTTPStatus.SERVICE_UNAVAILABLE,
    KernelUnavailableError: HTTPStatus.SERVICE_UNAVAILABLE,
    WorkspaceUnavailableError: HTTPStatus.SERVICE_UNAVAILABLE,
    ConfigError: HTTPStatus.INTERNAL_SERVER_ERROR,
}

#: Errors after which the client should simply try again a little later.
RETRY_LATER_ERROR_TYPES: Final[tuple[type[ExecServerError], ...]] = (QueueFullError, QueueTimeoutError)
RETRY_AFTER_SECONDS: Final = 5


def status_for_error(error: ExecServerError) -> HTTPStatus:
    """Status for a domain error; subclasses inherit their parent's; anything unmapped is a 500."""
    for error_type in type(error).__mro__:
        if error_type in STATUS_BY_ERROR_TYPE:
            return STATUS_BY_ERROR_TYPE[error_type]
    return HTTPStatus.INTERNAL_SERVER_ERROR


def should_retry_later(error: ExecServerError) -> bool:
    return isinstance(error, RETRY_LATER_ERROR_TYPES)

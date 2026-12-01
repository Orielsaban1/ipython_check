"""Everything the clients need to know about the server's wire formats."""

from __future__ import annotations

from enum import StrEnum
from typing import Final


class Transport(StrEnum):
    HTTP = "http"
    TCP = "tcp"
    UDP = "udp"


DEFAULT_HOST: Final = "127.0.0.1"
DEFAULT_PORT_BY_TRANSPORT: Final = {Transport.HTTP: 8000, Transport.TCP: 8001, Transport.UDP: 8002}
#: Keep above the server's exec_timeout_max, so the server - not the client - ends a long run.
DEFAULT_TIMEOUT_SECONDS: Final = 660.0
TEXT_ENCODING: Final = "utf-8"


class Command(StrEnum):
    """Commands of the server's JSON protocol (also used to pick HTTP routes)."""

    PING = "ping"
    EXECUTE = "execute"
    KERNEL_STATUS = "kernel_status"
    INTERRUPT_KERNEL = "interrupt_kernel"
    RESTART_KERNEL = "restart_kernel"
    LIST_FILES = "list_files"
    SHOW_SETTINGS = "show_settings"


class JobField(StrEnum):
    CODE = "code"
    VARIABLES = "variables"
    RETURN_VARIABLES = "return_variables"
    TIMEOUT = "timeout"


class MessageField(StrEnum):
    COMMAND = "command"
    REQUEST_ID = "request_id"
    API_KEY = "api_key"
    OK = "ok"
    RESULT = "result"
    ERROR = "error"


class ErrorField(StrEnum):
    TYPE = "type"
    MESSAGE = "message"
    STATUS = "status"


# --- HTTP ----------------------------------------------------------------------
class HttpMethod(StrEnum):
    GET = "GET"
    POST = "POST"
    DELETE = "DELETE"


HTTP_ROUTE_BY_COMMAND: Final = {
    Command.PING: (HttpMethod.GET, "/health"),
    Command.EXECUTE: (HttpMethod.POST, "/execute"),
    Command.KERNEL_STATUS: (HttpMethod.GET, "/kernel/status"),
    Command.INTERRUPT_KERNEL: (HttpMethod.POST, "/kernel/interrupt"),
    Command.RESTART_KERNEL: (HttpMethod.POST, "/kernel/restart"),
    Command.LIST_FILES: (HttpMethod.GET, "/files"),
    Command.SHOW_SETTINGS: (HttpMethod.GET, "/config"),
}
FILES_ROUTE: Final = "/files"
EXECUTE_FILE_ROUTE: Final = "/execute/file"
API_KEY_HEADER: Final = "X-API-Key"
JSON_MEDIA_TYPE: Final = "application/json"
DEFAULT_UPLOAD_MEDIA_TYPE: Final = "application/octet-stream"
UPLOAD_FILE_FIELD: Final = "file"
UPLOAD_PATH_FIELD: Final = "path"
HTTP_ERROR_DETAIL_FIELD: Final = "detail"
HTTP_ERROR_TYPE: Final = "HTTPError"
ACCEPT_HEADER: Final = "Accept"
CONTENT_TYPE_HEADER: Final = "Content-Type"

# --- TCP / UDP -----------------------------------------------------------------
TCP_MESSAGE_DELIMITER: Final = b"\n"
UDP_RECEIVE_BUFFER_BYTES: Final = 65_535
REQUEST_ID_LENGTH: Final = 12
UNKNOWN_ERROR_TYPE: Final = "Error"
UNKNOWN_ERROR_STATUS: Final = 500

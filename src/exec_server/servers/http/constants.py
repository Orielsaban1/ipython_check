"""HTTP transport constants: routes, headers, tags, and server tuning."""

from __future__ import annotations

from enum import StrEnum
from typing import Final


class Route:
    """URL paths. Routers use the prefixes; the full paths are for clients and tests."""

    HEALTH: Final = "/health"
    EXECUTE: Final = "/execute"
    EXECUTE_FILE: Final = "/execute/file"
    KERNEL_PREFIX: Final = "/kernel"
    KERNEL_STATUS: Final = "/status"
    KERNEL_INTERRUPT: Final = "/interrupt"
    KERNEL_RESTART: Final = "/restart"
    FILES_PREFIX: Final = "/files"
    FILE_PATH: Final = "/{file_path:path}"
    SETTINGS: Final = "/config"


class Header:
    API_KEY: Final = "X-API-Key"
    REQUEST_ID: Final = "X-Request-ID"
    RETRY_AFTER: Final = "Retry-After"
    CONTENT_DISPOSITION: Final = "Content-Disposition"
    CONTENT_LENGTH: Final = "Content-Length"
    WWW_AUTHENTICATE: Final = "WWW-Authenticate"


class Tag(StrEnum):
    """Groups in the OpenAPI docs at /docs."""

    HEALTH = "health"
    EXECUTE = "execute"
    KERNEL = "kernel"
    FILES = "files"
    SETTINGS = "settings"


API_TITLE: Final = "IPython Exec Server"
API_DESCRIPTION: Final = "Run Python code from many clients in one long-lived IPython kernel."
API_KEY_AUTH_SCHEME: Final = "APIKey"

UPLOAD_CHUNK_BYTES: Final = 1024 * 1024
DEFAULT_DOWNLOAD_MEDIA_TYPE: Final = "application/octet-stream"
ATTACHMENT_DISPOSITION: Final = 'attachment; filename="{file_name}"'
ERROR_DETAIL_FIELD: Final = "detail"

IPV6_ADDRESS_SEPARATOR: Final = ":"
GRACEFUL_SHUTDOWN_SECONDS: Final = 10
STARTUP_POLL_SECONDS: Final = 0.01

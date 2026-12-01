"""Names used by the socket protocol (TCP and UDP). Field names live in ``schemas.py``."""

from __future__ import annotations

from enum import StrEnum
from typing import Final


class Command(StrEnum):
    PING = "ping"
    EXECUTE = "execute"
    KERNEL_STATUS = "kernel_status"
    INTERRUPT_KERNEL = "interrupt_kernel"
    RESTART_KERNEL = "restart_kernel"
    LIST_FILES = "list_files"
    SHOW_SETTINGS = "show_settings"


#: A request without a "command" runs code, so {"code": "1 + 1"} is a complete request.
DEFAULT_COMMAND: Final = Command.EXECUTE

#: Commands that work without the API key (like GET /health over HTTP).
COMMANDS_WITHOUT_API_KEY: Final = frozenset({Command.PING})

INTERNAL_ERROR_MESSAGE: Final = "internal server error"
TEXT_ENCODING: Final = "utf-8"
API_KEY_FIELD: Final = "api_key"

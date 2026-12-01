"""``SocketRequestDispatcher`` - one raw request in, one raw response out (used by the TCP and UDP servers).

It never raises for a bad request: invalid JSON, unknown commands, a wrong API
key and domain errors all become a failure response.
"""

from __future__ import annotations

import logging
import secrets
from collections.abc import Mapping

from exec_server.domain.errors import AuthenticationError, ExecServerError, UnknownCommandError
from exec_server.servers.shared.request_ids import new_request_id
from exec_server.servers.socket_protocol.commands import COMMAND_HANDLERS, CommandHandler
from exec_server.servers.socket_protocol.constants import (
    API_KEY_FIELD,
    COMMANDS_WITHOUT_API_KEY,
    INTERNAL_ERROR_MESSAGE,
)
from exec_server.servers.socket_protocol.schemas import SocketRequest
from exec_server.servers.socket_protocol.utils import (
    decode_socket_request,
    encode_failure_response,
    encode_success_response,
)
from exec_server.services.application_services import ApplicationServices

logger = logging.getLogger(__name__)


class SocketRequestDispatcher:
    def __init__(
        self,
        application_services: ApplicationServices,
        command_handlers: Mapping[str, CommandHandler] = COMMAND_HANDLERS,
    ) -> None:
        self._application_services = application_services
        self._command_handlers = command_handlers
        self._expected_api_key = application_services.settings.api_key

    async def handle_raw_request(self, raw_request: bytes) -> bytes:
        request_id = new_request_id()
        try:
            request = decode_socket_request(raw_request)
            request_id = request.request_id or request_id
            handler = self._find_handler(request.command)
            self._check_api_key(request)
            result = await handler(self._application_services, request.arguments, request_id)
        except ExecServerError as error:
            return encode_failure_response(error, request_id)
        except Exception:
            logger.exception("[%s] unexpected error while handling a socket request", request_id)
            return encode_failure_response(ExecServerError(INTERNAL_ERROR_MESSAGE), request_id)
        return encode_success_response(request_id, request.command, result)

    def _find_handler(self, command: str) -> CommandHandler:
        handler = self._command_handlers.get(command)
        if handler is None:
            raise UnknownCommandError(f"unknown command {command!r}; available: {sorted(self._command_handlers)}")
        return handler

    def _check_api_key(self, request: SocketRequest) -> None:
        if not self._expected_api_key or request.command in COMMANDS_WITHOUT_API_KEY:
            return
        provided = request.api_key or ""
        if not secrets.compare_digest(provided, self._expected_api_key):
            raise AuthenticationError(f"missing or invalid {API_KEY_FIELD}")

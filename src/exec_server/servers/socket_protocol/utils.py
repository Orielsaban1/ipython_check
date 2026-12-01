"""Stateless encoding and decoding of socket-protocol messages."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from pydantic import BaseModel, ValidationError

from exec_server.domain.errors import ExecServerError, InvalidRequestMessageError
from exec_server.servers.shared.error_status import status_for_error
from exec_server.servers.shared.json_schemas import ExecuteRequestBody
from exec_server.servers.socket_protocol.constants import TEXT_ENCODING
from exec_server.servers.socket_protocol.schemas import (
    SocketErrorBody,
    SocketFailureResponse,
    SocketRequest,
    SocketSuccessResponse,
)


def decode_socket_request(raw_request: bytes) -> SocketRequest:
    """Parse a request envelope. Raises ``InvalidRequestMessageError`` unless it is a valid JSON object."""
    try:
        return SocketRequest.model_validate_json(raw_request)
    except ValidationError as exc:
        raise InvalidRequestMessageError(f"invalid request: {summarize_validation_error(exc)}") from None


def parse_execute_arguments(arguments: Mapping[str, Any]) -> ExecuteRequestBody:
    """The arguments of an execute command. Raises ``InvalidRequestMessageError`` naming each bad field."""
    try:
        return ExecuteRequestBody.model_validate(arguments)
    except ValidationError as exc:
        raise InvalidRequestMessageError(f"invalid execute request: {summarize_validation_error(exc)}") from None


def encode_success_response(request_id: str, command: str, result: Any) -> bytes:
    return encode_message(SocketSuccessResponse(request_id=request_id, command=command, result=result))


def encode_failure_response(error: ExecServerError, request_id: str | None) -> bytes:
    body = SocketErrorBody(type=type(error).__name__, message=str(error), status=status_for_error(error))
    return encode_message(SocketFailureResponse(request_id=request_id, error=body))


def encode_message(message: BaseModel) -> bytes:
    """Compact JSON on a single line (TCP separates messages with newlines)."""
    return message.model_dump_json().encode(TEXT_ENCODING)


def as_json_data(body: BaseModel) -> Any:
    """A response body as plain JSON data (dicts, lists, strings ...)."""
    return body.model_dump(mode="json")


def summarize_validation_error(error: ValidationError) -> str:
    """One readable line: ``field: problem; field: problem``."""
    return "; ".join(f"{'.'.join(map(str, item['loc'])) or 'request'}: {item['msg']}" for item in error.errors())

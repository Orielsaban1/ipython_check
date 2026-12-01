"""JSON schemas of the socket protocol's envelopes (requests and responses).

    request : {"command": "execute", "request_id": "optional", "api_key": "if set", ...arguments}
    success : {"ok": true,  "request_id": "...", "command": "execute", "result": {...}}
    failure : {"ok": false, "request_id": "...", "error": {"type": "...", "message": "...", "status": 503}}

``protocol_json_schema()`` publishes them (``exec-server --print-protocol-schema``),
so clients in any language can be generated or validated against them.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from exec_server.servers.shared.json_schemas import ExecuteRequestBody
from exec_server.servers.socket_protocol.constants import DEFAULT_COMMAND, Command


class SocketRequest(BaseModel):
    """The envelope of every request; the command's own arguments travel next to these fields."""

    model_config = ConfigDict(extra="allow")

    command: str = Field(DEFAULT_COMMAND, description=f"One of: {', '.join(Command)}")
    request_id: str | None = Field(None, description="Echoed in the response; generated when missing")
    api_key: str | None = Field(None, description="Required when the server has an API key (not for ping)")

    @property
    def arguments(self) -> dict[str, Any]:
        """Everything in the request that is not part of the envelope."""
        return dict(self.model_extra or {})


class SocketErrorBody(BaseModel):
    type: str = Field(description="The error's name, e.g. QueueFullError")
    message: str
    status: int = Field(description="HTTP-style status code, the same as the HTTP server would answer")


class SocketSuccessResponse(BaseModel):
    ok: Literal[True] = True
    request_id: str
    command: str
    result: Any


class SocketFailureResponse(BaseModel):
    ok: Literal[False] = False
    request_id: str | None
    error: SocketErrorBody


def protocol_json_schema() -> dict[str, Any]:
    """JSON Schema of every message in the protocol, keyed by message name."""
    return {
        "request": SocketRequest.model_json_schema(),
        "execute_arguments": ExecuteRequestBody.model_json_schema(),
        "success_response": SocketSuccessResponse.model_json_schema(),
        "failure_response": SocketFailureResponse.model_json_schema(),
    }

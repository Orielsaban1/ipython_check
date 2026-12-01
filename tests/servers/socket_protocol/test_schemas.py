import pytest
from pydantic import ValidationError

from exec_server.servers.socket_protocol.schemas import (
    SocketErrorBody,
    SocketFailureResponse,
    SocketRequest,
    SocketSuccessResponse,
    protocol_json_schema,
)

# --- success --------------------------------------------------------------------


def test_request_separates_the_envelope_from_the_arguments():
    request = SocketRequest.model_validate({"command": "execute", "request_id": "r1", "api_key": "k", "code": "1"})
    assert (request.command, request.request_id, request.api_key) == ("execute", "r1", "k")
    assert request.arguments == {"code": "1"}


def test_request_without_a_command_is_an_execute_request():
    assert SocketRequest.model_validate({"code": "1"}).command == "execute"


def test_success_and_failure_responses_say_ok_true_and_false():
    success = SocketSuccessResponse(request_id="r1", command="ping", result={"message": "pong"})
    failure = SocketFailureResponse(request_id="r1", error=SocketErrorBody(type="X", message="m", status=503))
    assert (success.ok, failure.ok) == (True, False)


def test_published_schema_describes_every_message():
    schema = protocol_json_schema()
    assert set(schema) == {"request", "execute_arguments", "success_response", "failure_response"}
    assert "code" in schema["execute_arguments"]["properties"]
    assert {"type", "message", "status"} <= set(schema["failure_response"]["$defs"]["SocketErrorBody"]["properties"])


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize(
    "message",
    [{"command": 5}, {"request_id": 7}, {"api_key": ["k"]}],
    ids=["command-not-text", "request-id-not-text", "api-key-not-text"],
)
def test_envelope_with_wrong_types_is_rejected(message):
    with pytest.raises(ValidationError):
        SocketRequest.model_validate(message)

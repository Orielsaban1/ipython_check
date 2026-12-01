import json

import pytest

from exec_server.domain.errors import InvalidRequestMessageError, QueueFullError
from exec_server.servers.shared.json_schemas import MessageBody
from exec_server.servers.socket_protocol.utils import (
    as_json_data,
    decode_socket_request,
    encode_failure_response,
    encode_message,
    encode_success_response,
    parse_execute_arguments,
)

# --- success --------------------------------------------------------------------


def test_valid_request_is_decoded():
    request = decode_socket_request(b'{"command": "ping", "request_id": "r1"}')
    assert (request.command, request.request_id) == ("ping", "r1")


def test_execute_arguments_become_a_request_body():
    body = parse_execute_arguments({"code": "x", "return_variables": ["x"]})
    assert (body.code, body.return_variables) == ("x", ["x"])


def test_success_response_is_one_compact_line():
    encoded = encode_success_response("r1", "ping", {"text": "a\nb", "name": "héllo wörld"})
    assert b"\n" not in encoded
    assert json.loads(encoded) == {
        "ok": True,
        "request_id": "r1",
        "command": "ping",
        "result": {"text": "a\nb", "name": "héllo wörld"},
    }


def test_failure_response_names_the_error_and_its_status():
    reply = json.loads(encode_failure_response(QueueFullError("full"), "r1"))
    assert reply == {
        "ok": False,
        "request_id": "r1",
        "error": {"type": "QueueFullError", "message": "full", "status": 503},
    }


def test_model_is_encoded_and_converted_to_plain_data():
    assert json.loads(encode_message(MessageBody(message="hi"))) == as_json_data(MessageBody(message="hi"))


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize(
    "raw", [b"not json", b"\xff\xfe", b"[1, 2]", b'"text"'], ids=["text", "bad-utf8", "list", "string"]
)
def test_anything_but_a_json_object_is_rejected(raw):
    with pytest.raises(InvalidRequestMessageError, match="invalid request"):
        decode_socket_request(raw)


@pytest.mark.parametrize(
    "arguments, problem",
    [({}, "code: Field required"), ({"code": "1", "extra": 1}, "extra: Extra inputs are not permitted")],
    ids=["missing-code", "unknown-field"],
)
def test_bad_execute_arguments_name_the_field(arguments, problem):
    with pytest.raises(InvalidRequestMessageError, match=problem):
        parse_execute_arguments(arguments)

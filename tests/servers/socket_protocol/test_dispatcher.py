import json

import pytest

from exec_server.domain.errors import QueueFullError
from exec_server.servers.socket_protocol.dispatcher import SocketRequestDispatcher

pytestmark = pytest.mark.anyio


async def dispatch(dispatcher, message):
    raw = message if isinstance(message, bytes) else json.dumps(message).encode()
    return json.loads(await dispatcher.handle_raw_request(raw))


# --- success --------------------------------------------------------------------


async def test_request_without_a_command_executes_code(request_dispatcher):
    reply = await dispatch(request_dispatcher, {"code": "6 * 7"})
    assert (reply["ok"], reply["command"], reply["result"]["result"]) == (True, "execute", "42")


async def test_client_request_id_is_echoed(request_dispatcher):
    assert (await dispatch(request_dispatcher, {"command": "ping", "request_id": "my-id"}))["request_id"] == "my-id"


async def test_request_id_is_generated_when_missing(request_dispatcher):
    assert len((await dispatch(request_dispatcher, {"command": "ping"}))["request_id"]) == 12


async def test_correct_api_key_is_accepted(protected_request_dispatcher):
    assert (await dispatch(protected_request_dispatcher, {"code": "1", "api_key": "secret"}))["ok"] is True


async def test_ping_works_without_the_api_key(protected_request_dispatcher):
    assert (await dispatch(protected_request_dispatcher, {"command": "ping"}))["ok"] is True


async def test_extra_command_can_be_plugged_in(fake_application_services):
    async def say_hello(services, arguments, request_id):
        return {"hello": arguments.get("name")}

    dispatcher = SocketRequestDispatcher(fake_application_services, command_handlers={"hello": say_hello})
    assert (await dispatch(dispatcher, {"command": "hello", "name": "Dana"}))["result"] == {"hello": "Dana"}


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize("raw", [b"not json", b"\xff\xfe", b"[1, 2]"], ids=["text", "bad-utf8", "list"])
async def test_malformed_request_gets_a_400_error_reply(request_dispatcher, raw):
    reply = await dispatch(request_dispatcher, raw)
    assert (reply["ok"], reply["error"]["type"], reply["error"]["status"]) == (False, "InvalidRequestMessageError", 400)


async def test_unknown_command_is_rejected(request_dispatcher):
    reply = await dispatch(request_dispatcher, {"command": "format_disk"})
    assert reply["error"]["type"] == "UnknownCommandError"
    assert "available" in reply["error"]["message"]


@pytest.mark.parametrize("api_key", [None, "wrong"], ids=["missing", "wrong"])
async def test_wrong_api_key_is_rejected_and_nothing_runs(protected_request_dispatcher, fake_kernel, api_key):
    message = {"code": "1"} | ({"api_key": api_key} if api_key is not None else {})
    reply = await dispatch(protected_request_dispatcher, message)
    assert (reply["error"]["type"], reply["error"]["status"]) == ("AuthenticationError", 401)
    assert fake_kernel.received_cells == []


async def test_api_key_that_is_not_text_is_an_invalid_request(protected_request_dispatcher):
    reply = await dispatch(protected_request_dispatcher, {"code": "1", "api_key": 123})
    assert reply["error"]["type"] == "InvalidRequestMessageError"


async def test_busy_kernel_line_gets_a_503_reply(request_dispatcher, fake_access_queue):
    fake_access_queue.fail_with = QueueFullError("line is full")
    reply = await dispatch(request_dispatcher, {"code": "1", "request_id": "r9"})
    assert (reply["error"]["type"], reply["error"]["status"], reply["request_id"]) == ("QueueFullError", 503, "r9")


async def test_unexpected_crash_in_a_command_becomes_an_error_reply(fake_application_services):
    async def broken(services, arguments, request_id):
        raise RuntimeError("bug")

    dispatcher = SocketRequestDispatcher(fake_application_services, command_handlers={"broken": broken})
    reply = await dispatch(dispatcher, {"command": "broken"})
    assert (reply["ok"], reply["error"]["message"], reply["error"]["status"]) == (False, "internal server error", 500)

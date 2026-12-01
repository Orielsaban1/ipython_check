from exec_server.servers.socket_protocol.commands import COMMAND_HANDLERS
from exec_server.servers.socket_protocol.constants import COMMANDS_WITHOUT_API_KEY, DEFAULT_COMMAND, Command


def test_every_command_has_a_handler():
    assert set(COMMAND_HANDLERS) == set(Command)


def test_a_request_without_a_command_executes_code():
    assert DEFAULT_COMMAND is Command.EXECUTE


def test_only_ping_works_without_the_api_key():
    assert frozenset({Command.PING}) == COMMANDS_WITHOUT_API_KEY

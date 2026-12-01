from exec_client.constants import DEFAULT_PORT_BY_TRANSPORT, HTTP_ROUTE_BY_COMMAND, Command, Transport
from exec_server.domain.server_kind import ServerKind
from exec_server.servers.socket_protocol.constants import Command as ServerCommand
from exec_server.settings import Settings


def test_client_and_server_know_the_same_commands():
    assert {c.value for c in Command} == {c.value for c in ServerCommand}


def test_client_transports_match_the_server_kinds():
    assert {t.value for t in Transport} == {k.value for k in ServerKind}


def test_default_ports_match_the_server_defaults():
    defaults = Settings()
    assert {
        Transport.HTTP: defaults.http_port,
        Transport.TCP: defaults.tcp_port,
        Transport.UDP: defaults.udp_port,
    } == DEFAULT_PORT_BY_TRANSPORT


def test_every_command_has_an_http_route():
    assert set(HTTP_ROUTE_BY_COMMAND) == set(Command)

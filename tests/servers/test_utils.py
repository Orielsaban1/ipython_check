import pytest

from exec_server.domain.server_kind import ServerKind
from exec_server.servers.utils import stop_servers_quietly
from tests.fakes.fake_socket_server import FakeSocketServer

pytestmark = pytest.mark.anyio


class ServerThatFailsToStop(FakeSocketServer):
    async def _close_listening_socket(self) -> None:
        raise RuntimeError("cannot close")


async def test_every_server_is_stopped_in_the_given_order():
    events: list[str] = []
    servers = [FakeSocketServer(kind, events=events) for kind in (ServerKind.TCP, ServerKind.UDP)]
    for server in servers:
        await server.start_serving()
    await stop_servers_quietly(reversed(servers))
    assert events == ["tcp:open", "udp:open", "udp:close", "tcp:close"]


async def test_one_failing_server_does_not_stop_the_others_from_stopping(caplog):
    failing, healthy = ServerThatFailsToStop(ServerKind.TCP), FakeSocketServer(ServerKind.UDP)
    for server in (failing, healthy):
        await server.start_serving()
    await stop_servers_quietly([failing, healthy])
    assert not healthy.is_serving
    assert "Error while stopping the TCP server" in caplog.text

"""Clients pointed at real TCP/UDP servers that run on fake services. Used only by tests in tests/client/.

The clients block, so tests call them through ``asyncio.to_thread`` while the
servers run on the test's event loop.
"""

from __future__ import annotations

import pytest

from exec_client import TcpExecClient, UdpExecClient

CLIENT_TIMEOUT_SECONDS = 10


@pytest.fixture
def tcp_client(running_tcp_server):
    """A TcpExecClient for the running TCP server."""
    host, port = running_tcp_server.bound_address
    return TcpExecClient(host, port, timeout_seconds=CLIENT_TIMEOUT_SECONDS)


@pytest.fixture
def udp_client(running_udp_server):
    """A UdpExecClient for the running UDP server."""
    host, port = running_udp_server.bound_address
    return UdpExecClient(host, port, timeout_seconds=CLIENT_TIMEOUT_SECONDS)


@pytest.fixture(params=["tcp", "udp"])
def any_socket_client(request):
    """The TCP and the UDP client - they speak the same JSON protocol."""
    return request.getfixturevalue(f"{request.param}_client")

"""``connect`` - named connections, each with its own parameters.

    from exec_client import connect

    worker = connect("my_worker", transport="tcp", parameters={"host": "127.0.0.1", "port": 8001})
    backup = connect("backup", transport="http", parameters={"host": "10.0.0.5", "api_key": "secret"})

    worker.send_command("10 + 20")["result"]     # '30'
    worker.client.kernel_status()                # every other command lives on the underlying client

Parameters (all optional): host (127.0.0.1), port (http 8000, tcp 8001, udp 8002),
api_key (None), timeout_seconds (660).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, fields
from typing import Any, Final

from exec_client.base_client import ExecClient
from exec_client.constants import DEFAULT_HOST, DEFAULT_PORT_BY_TRANSPORT, DEFAULT_TIMEOUT_SECONDS, Transport
from exec_client.http_client import HttpExecClient
from exec_client.tcp_client import TcpExecClient
from exec_client.udp_client import UdpExecClient

CLIENT_BY_TRANSPORT: Final[dict[Transport, type[ExecClient]]] = {
    Transport.HTTP: HttpExecClient,
    Transport.TCP: TcpExecClient,
    Transport.UDP: UdpExecClient,
}


@dataclass(frozen=True)
class ConnectionParameters:
    """Where one connection goes and how it talks; built from the ``parameters`` dict."""

    host: str = DEFAULT_HOST
    port: int | None = None  # None: the default port of the transport
    api_key: str | None = None
    timeout_seconds: float = DEFAULT_TIMEOUT_SECONDS

    @classmethod
    def from_mapping(cls, parameters: Mapping[str, Any] | None) -> ConnectionParameters:
        """Raises ``ValueError`` for a key that is not a parameter (a typo like ``hots``)."""
        allowed = sorted(field.name for field in fields(cls))
        unknown = sorted(set(parameters or {}) - set(allowed))
        if unknown:
            raise ValueError(f"unknown connection parameter(s) {unknown}; allowed: {allowed}")
        return cls(**(parameters or {}))

    def port_for(self, transport: Transport) -> int:
        return self.port if self.port is not None else DEFAULT_PORT_BY_TRANSPORT[transport]


class ExecConnection:
    """One named connection to an exec server, with its own transport and parameters."""

    def __init__(self, name: str, transport: Transport, parameters: ConnectionParameters) -> None:
        self.name = name
        self.transport = transport
        self.parameters = parameters
        self.client: ExecClient = CLIENT_BY_TRANSPORT[transport](
            parameters.host, parameters.port_for(transport), parameters.api_key, parameters.timeout_seconds
        )

    def send_command(
        self,
        code: str,
        *,
        variables: dict[str, Any] | None = None,
        return_variables: list[str] | None = None,
        timeout: float | None = None,
    ) -> dict[str, Any]:
        """Run ``code`` in the server's IPython kernel and return the result dict."""
        return self.client.execute(code, variables=variables, return_variables=return_variables, timeout=timeout)

    def __repr__(self) -> str:
        return (
            f"ExecConnection(name={self.name!r}, transport={self.transport.value!r}, "
            f"host={self.client.host!r}, port={self.client.port})"
        )


def connect(
    name: str, transport: Transport | str = Transport.TCP, parameters: Mapping[str, Any] | None = None
) -> ExecConnection:
    """A named connection with its own parameters. Raises ``ValueError`` for a bad name, transport or key."""
    if not name.strip():
        raise ValueError("a connection needs a non-empty name")
    return ExecConnection(name, parse_transport(transport), ConnectionParameters.from_mapping(parameters))


def parse_transport(transport: Transport | str) -> Transport:
    try:
        return Transport(str(transport).strip().lower())
    except ValueError:
        available = [t.value for t in Transport]
        raise ValueError(f"unknown transport {transport!r}; available: {available}") from None

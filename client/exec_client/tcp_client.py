"""``TcpExecClient`` - one connection per command: one JSON line out, one JSON line back."""

from __future__ import annotations

import socket

from exec_client.constants import TCP_MESSAGE_DELIMITER
from exec_client.json_socket_client import JsonSocketClient


class TcpExecClient(JsonSocketClient):
    def _exchange(self, request: bytes) -> bytes:
        with socket.create_connection((self.host, self.port), timeout=self.timeout_seconds) as connection:
            connection.sendall(request + TCP_MESSAGE_DELIMITER)
            with connection.makefile("rb") as reader:
                reply = reader.readline()
        if not reply:
            raise ConnectionError("the TCP server closed the connection without answering")
        return reply

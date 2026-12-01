"""``UdpExecClient`` - one datagram out, one datagram back.

Keep outputs small (one datagram is ~64 KB). Requests are never re-sent, so
code can never run twice; a lost datagram surfaces as ``TimeoutError``.
"""

from __future__ import annotations

import socket

from exec_client.constants import UDP_RECEIVE_BUFFER_BYTES
from exec_client.json_socket_client import JsonSocketClient


class UdpExecClient(JsonSocketClient):
    def _exchange(self, request: bytes) -> bytes:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as udp_socket:
            udp_socket.settimeout(self.timeout_seconds)
            udp_socket.sendto(request, (self.host, self.port))
            reply, _ = udp_socket.recvfrom(UDP_RECEIVE_BUFFER_BYTES)
        return reply

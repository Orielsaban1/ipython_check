"""``DatagramReceiver`` - the asyncio protocol object that hands each received datagram on."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Callable

from exec_server.servers.socket_server import SocketAddress

logger = logging.getLogger(__name__)

DatagramHandler = Callable[[bytes, SocketAddress], None]


class DatagramReceiver(asyncio.DatagramProtocol):
    """Calls ``on_datagram(data, sender_address)`` for every datagram the socket receives."""

    def __init__(self, on_datagram: DatagramHandler) -> None:
        self._on_datagram = on_datagram

    def datagram_received(self, data: bytes, addr: tuple[str | object, int]) -> None:
        self._on_datagram(data, (str(addr[0]), int(addr[1])))

    def error_received(self, exc: Exception) -> None:
        logger.warning("UDP socket error: %s", exc)

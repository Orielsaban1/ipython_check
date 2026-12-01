"""UDP transport constants."""

from __future__ import annotations

from typing import Final

MAXIMUM_IP_PACKET_BYTES: Final = 65_535
IPV4_HEADER_BYTES: Final = 20
UDP_HEADER_BYTES: Final = 8

#: Largest payload one IPv4 UDP datagram can carry (65,507 bytes).
MAXIMUM_DATAGRAM_BYTES: Final = MAXIMUM_IP_PACKET_BYTES - IPV4_HEADER_BYTES - UDP_HEADER_BYTES

#: Where a client should go when a response is too big for one datagram.
LARGE_RESPONSE_ADVICE: Final = "use the TCP or HTTP server"

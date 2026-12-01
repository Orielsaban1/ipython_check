"""Stateless helpers for the UDP transport."""

from __future__ import annotations

from exec_server.domain.errors import ExecServerError, ResponseTooLargeError
from exec_server.servers.socket_protocol.utils import decode_socket_request, encode_failure_response
from exec_server.servers.udp.constants import LARGE_RESPONSE_ADVICE


def request_id_of_datagram(datagram: bytes) -> str | None:
    """The request id inside a datagram, or None if it has none or is not a valid request."""
    try:
        return decode_socket_request(datagram).request_id
    except ExecServerError:
        return None


def fit_response_into_datagram(response: bytes, datagram: bytes, maximum_datagram_bytes: int) -> bytes:
    """``response`` if it fits in one datagram, else a ``ResponseTooLargeError`` reply to the same request."""
    if len(response) <= maximum_datagram_bytes:
        return response
    error = ResponseTooLargeError(
        f"response is {len(response)} bytes, more than one UDP datagram "
        f"({maximum_datagram_bytes}); {LARGE_RESPONSE_ADVICE}"
    )
    return encode_failure_response(error, request_id_of_datagram(datagram))

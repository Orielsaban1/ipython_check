import json

from exec_server.servers.udp.utils import fit_response_into_datagram, request_id_of_datagram


def test_request_id_is_read_from_a_valid_datagram():
    assert request_id_of_datagram(b'{"command": "ping", "request_id": "u1"}') == "u1"


def test_invalid_datagram_has_no_request_id():
    assert request_id_of_datagram(b"not json") is None


def test_small_response_is_kept():
    assert fit_response_into_datagram(b"small", b"{}", maximum_datagram_bytes=10) == b"small"


def test_too_large_response_becomes_an_error_for_the_same_request():
    reply = json.loads(fit_response_into_datagram(b"x" * 500, b'{"request_id": "big"}', maximum_datagram_bytes=300))
    assert (reply["request_id"], reply["error"]["type"], reply["error"]["status"]) == (
        "big",
        "ResponseTooLargeError",
        413,
    )
    assert "use the TCP or HTTP server" in reply["error"]["message"]

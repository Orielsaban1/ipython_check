from exec_server.servers.udp.constants import LARGE_RESPONSE_ADVICE, MAXIMUM_DATAGRAM_BYTES


def test_maximum_datagram_is_the_ipv4_udp_payload_limit():
    assert MAXIMUM_DATAGRAM_BYTES == 65_507


def test_large_response_advice_points_to_the_stream_servers():
    assert "TCP" in LARGE_RESPONSE_ADVICE and "HTTP" in LARGE_RESPONSE_ADVICE

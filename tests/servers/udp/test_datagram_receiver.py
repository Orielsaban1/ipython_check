from exec_server.servers.udp.datagram_receiver import DatagramReceiver


def test_each_datagram_is_handed_on_with_the_sender_address():
    received = []
    DatagramReceiver(lambda data, sender: received.append((data, sender))).datagram_received(b"hi", ("127.0.0.1", 5000))
    assert received == [(b"hi", ("127.0.0.1", 5000))]


def test_socket_errors_are_logged_not_raised(caplog):
    DatagramReceiver(lambda data, sender: None).error_received(ConnectionRefusedError("refused"))
    assert "UDP socket error: refused" in caplog.text

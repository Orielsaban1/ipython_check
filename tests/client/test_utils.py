import io
import urllib.error

from exec_client.utils import (
    encode_multipart_form,
    new_request_id,
    request_error_from_http,
    request_error_from_socket_reply,
)


def http_error(status, body):
    return urllib.error.HTTPError("http://x", status, "error", {}, io.BytesIO(body))


def test_request_ids_are_short_and_unique():
    ids = {new_request_id() for _ in range(100)}
    assert len(ids) == 100 and all(len(request_id) == 12 for request_id in ids)


def test_http_error_keeps_the_server_detail():
    error = request_error_from_http(http_error(404, b'{"detail": "No such file: x"}'))
    assert (error.status, error.message) == (404, "No such file: x")


def test_http_error_with_structured_detail_becomes_json_text():
    error = request_error_from_http(http_error(422, b'{"detail": [{"loc": ["code"]}]}'))
    assert error.message == '[{"loc": ["code"]}]'


def test_http_error_without_json_keeps_the_raw_body():
    assert request_error_from_http(http_error(502, b"Bad Gateway")).message == "Bad Gateway"


def test_socket_error_body_becomes_a_request_error():
    error = request_error_from_socket_reply({"type": "QueueFullError", "message": "full", "status": 503})
    assert (error.status, error.error_type, error.message) == (503, "QueueFullError", "full")


def test_incomplete_socket_error_body_gets_safe_defaults():
    error = request_error_from_socket_reply({})
    assert (error.status, error.error_type) == (500, "Error")


def test_multipart_form_carries_fields_and_file(tmp_path):
    upload = tmp_path / "note.txt"
    upload.write_text("hello")
    body, content_type = encode_multipart_form(upload, {"path": "notes/note.txt"})
    boundary = content_type.split("boundary=")[1]
    assert content_type.startswith("multipart/form-data")
    assert b'name="path"\r\n\r\nnotes/note.txt' in body and b'filename="note.txt"' in body and b"hello" in body
    assert body.endswith(f"--{boundary}--\r\n".encode())

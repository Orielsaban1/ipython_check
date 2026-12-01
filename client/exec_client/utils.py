"""Stateless helpers shared by the clients."""

from __future__ import annotations

import json
import mimetypes
import urllib.error
import uuid
from pathlib import Path
from typing import Any

from exec_client.constants import (
    DEFAULT_UPLOAD_MEDIA_TYPE,
    HTTP_ERROR_DETAIL_FIELD,
    HTTP_ERROR_TYPE,
    REQUEST_ID_LENGTH,
    TEXT_ENCODING,
    UNKNOWN_ERROR_STATUS,
    UNKNOWN_ERROR_TYPE,
    UPLOAD_FILE_FIELD,
    ErrorField,
)
from exec_client.errors import ExecServerRequestError


def new_request_id() -> str:
    return uuid.uuid4().hex[:REQUEST_ID_LENGTH]


def request_error_from_http(error: urllib.error.HTTPError) -> ExecServerRequestError:
    """An HTTP error response as ``ExecServerRequestError`` (keeps the server's ``detail``)."""
    raw_body = error.read().decode(TEXT_ENCODING, errors="replace")
    try:
        detail = json.loads(raw_body).get(HTTP_ERROR_DETAIL_FIELD, raw_body)
    except (ValueError, AttributeError):
        detail = raw_body
    message = detail if isinstance(detail, str) else json.dumps(detail)
    return ExecServerRequestError(error.code, HTTP_ERROR_TYPE, message)


def request_error_from_socket_reply(error_body: dict[str, Any]) -> ExecServerRequestError:
    """The ``error`` object of a TCP/UDP failure reply as ``ExecServerRequestError``."""
    return ExecServerRequestError(
        error_body.get(ErrorField.STATUS, UNKNOWN_ERROR_STATUS),
        error_body.get(ErrorField.TYPE, UNKNOWN_ERROR_TYPE),
        error_body.get(ErrorField.MESSAGE, ""),
    )


def encode_multipart_form(file_path: Path, fields: dict[str, str]) -> tuple[bytes, str]:
    """A multipart/form-data body with ``fields`` and the file; returns (body, content type)."""
    boundary = uuid.uuid4().hex
    parts = [
        f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode(TEXT_ENCODING)
        for name, value in fields.items()
    ]
    media_type = mimetypes.guess_type(file_path.name)[0] or DEFAULT_UPLOAD_MEDIA_TYPE
    file_header = (
        f'--{boundary}\r\nContent-Disposition: form-data; name="{UPLOAD_FILE_FIELD}"; filename="{file_path.name}"\r\n'
        f"Content-Type: {media_type}\r\n\r\n"
    )
    parts.append(file_header.encode(TEXT_ENCODING) + file_path.read_bytes() + b"\r\n")
    parts.append(f"--{boundary}--\r\n".encode(TEXT_ENCODING))
    return b"".join(parts), f"multipart/form-data; boundary={boundary}"

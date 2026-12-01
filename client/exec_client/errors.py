"""The one error clients raise for an answer the server refused."""

from __future__ import annotations


class ExecServerRequestError(RuntimeError):
    """The server answered with an error (invalid request, busy, wrong API key ...).

    ``status`` is the HTTP-style code (400, 401, 404, 413, 422, 503 ...), the
    same over every transport. Connection problems raise ``OSError`` instead.
    """

    def __init__(self, status: int, error_type: str, message: str) -> None:
        super().__init__(f"{error_type} ({status}): {message}")
        self.status = status
        self.error_type = error_type
        self.message = message

"""The kinds of server the application can run."""

from __future__ import annotations

from enum import StrEnum


class ServerKind(StrEnum):
    HTTP = "http"  # FastAPI, JSON over HTTP
    TCP = "tcp"  # one JSON message per line
    UDP = "udp"  # one JSON message per datagram

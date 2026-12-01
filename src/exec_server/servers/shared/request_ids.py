"""Short ids that tie a request to its log lines and its response."""

from __future__ import annotations

import uuid
from typing import Final

REQUEST_ID_LENGTH: Final = 12


def new_request_id() -> str:
    return uuid.uuid4().hex[:REQUEST_ID_LENGTH]

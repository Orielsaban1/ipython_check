"""TCP transport constants."""

from __future__ import annotations

from typing import Final

#: Every request and every response is exactly one line.
MESSAGE_DELIMITER: Final = b"\n"

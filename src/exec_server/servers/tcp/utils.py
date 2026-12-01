"""Stateless helpers for the TCP transport."""

from __future__ import annotations

import asyncio

from exec_server.servers.tcp.constants import MESSAGE_DELIMITER


async def send_line(writer: asyncio.StreamWriter, message: bytes) -> None:
    """Write one message followed by the delimiter, and wait until it is flushed."""
    writer.write(message + MESSAGE_DELIMITER)
    await writer.drain()


def is_blank_line(line: bytes) -> bool:
    """Blank lines are keep-alives, not requests."""
    return not line.strip()

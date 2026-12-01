"""Stateless file helpers for the local-disk workspace."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

from exec_server.domain.errors import FileTooLargeError


async def write_chunks_with_size_limit(target: Path, content_chunks: AsyncIterator[bytes], maximum_bytes: int) -> int:
    """Write the chunks to ``target``; return the size. Raises ``FileTooLargeError`` past ``maximum_bytes``."""
    size_bytes = 0
    with target.open("wb") as output_file:
        async for chunk in content_chunks:
            size_bytes += len(chunk)
            if size_bytes > maximum_bytes:
                raise FileTooLargeError(f"File is larger than the limit of {maximum_bytes} bytes")
            await asyncio.to_thread(output_file.write, chunk)
    return size_bytes

"""Stateless helpers used by the composition root and the runtime."""

from __future__ import annotations

import asyncio
import os
import signal
from collections.abc import Iterable
from pathlib import Path
from typing import Final

from exec_server.domain.errors import WorkspaceUnavailableError

SHUTDOWN_SIGNALS: Final = (signal.SIGINT, signal.SIGTERM)


def ensure_writable_folder(path: Path) -> Path:
    """Create ``path`` if needed. Raises ``WorkspaceUnavailableError`` if it can't be created or written."""
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise WorkspaceUnavailableError(f"Cannot create workspace folder {path}: {exc}") from exc
    if not os.access(path, os.W_OK):
        raise WorkspaceUnavailableError(f"Workspace folder is not writable: {path}")
    return path


def create_shutdown_event_on_signals(signals: Iterable[signal.Signals] = SHUTDOWN_SIGNALS) -> asyncio.Event:
    """An event the running loop sets when one of ``signals`` arrives (call inside the loop)."""
    shutdown_requested = asyncio.Event()
    loop = asyncio.get_running_loop()
    for signal_number in signals:
        loop.add_signal_handler(signal_number, shutdown_requested.set)
    return shutdown_requested

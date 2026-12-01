"""Collects the output of one execution, with a size cap."""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from typing import Any

from .execution_result import PLAIN_TEXT_MIME_TYPE, ErrorDetails, OutputStream, RichOutput, RichOutputType
from .utils import remove_terminal_colors


class ExecutionOutputCollector:
    """Accumulates stdout, stderr, rich outputs and the error of one run.

    Everything counts toward ``maximum_characters``; once it is reached, more
    output is dropped and ``output_was_truncated`` becomes True. Kernels write
    into it while the code runs, so partial output survives a timeout.
    """

    def __init__(self, maximum_characters: int) -> None:
        self._maximum_characters = maximum_characters
        self._characters_used = 0
        self._stdout_parts: list[str] = []
        self._stderr_parts: list[str] = []
        self._rich_outputs: list[RichOutput] = []
        self.last_expression_value: str | None = None
        self.error: ErrorDetails | None = None
        self.output_was_truncated = False

    @property
    def stdout_text(self) -> str:
        return "".join(self._stdout_parts)

    @property
    def stderr_text(self) -> str:
        return "".join(self._stderr_parts)

    @property
    def rich_outputs(self) -> tuple[RichOutput, ...]:
        return tuple(self._rich_outputs)

    def add_stream_text(self, stream: OutputStream, text: str) -> None:
        """Add text the code wrote to stdout or stderr."""
        text = self._keep_what_fits(text)
        if text:
            (self._stderr_parts if stream is OutputStream.STDERR else self._stdout_parts).append(text)

    def add_rich_output(
        self, output_type: RichOutputType, mime_bundle: Mapping[str, Any], metadata: Mapping[str, Any] | None = None
    ) -> None:
        """Add a rich output; an ``execute_result`` also becomes ``last_expression_value``."""
        size = sum(len(v) if isinstance(v, str) else len(json.dumps(v, default=str)) for v in mime_bundle.values())
        if self._characters_used + size > self._maximum_characters:
            self.output_was_truncated = True
            return
        self._characters_used += size
        self._rich_outputs.append(RichOutput(output_type, dict(mime_bundle), dict(metadata or {})))
        if output_type is RichOutputType.EXECUTE_RESULT:
            plain_text = mime_bundle.get(PLAIN_TEXT_MIME_TYPE)
            self.last_expression_value = plain_text if isinstance(plain_text, str) else None

    def record_error(self, exception_name: str, exception_message: str, traceback_lines: Sequence[str] = ()) -> None:
        """Record the exception the code raised (terminal colours removed)."""
        clean_lines = tuple(remove_terminal_colors(line) for line in traceback_lines)
        self.error = ErrorDetails(exception_name, exception_message, clean_lines)

    def _keep_what_fits(self, text: str) -> str:
        room_left = self._maximum_characters - self._characters_used
        if len(text) > room_left:
            self.output_was_truncated = True
            text = text[: max(room_left, 0)]
        self._characters_used += len(text)
        return text

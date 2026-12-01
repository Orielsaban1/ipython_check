"""Domain constants."""

from __future__ import annotations

import re
from typing import Final

#: Terminal colour codes (IPython colours its tracebacks); removed before results leave the server.
TERMINAL_COLOR_CODES: Final = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")

#: Why a returned variable has no value.
NOT_EVALUATED_AFTER_ERROR: Final = "not evaluated (the code raised an error)"
NOT_EVALUATED_UNFINISHED_RUN: Final = "not evaluated (the run did not finish)"

MILLISECONDS_PER_SECOND: Final = 1000
TIMING_DECIMAL_PLACES: Final = 2

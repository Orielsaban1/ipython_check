"""A stand-in for *your* library. Put your real one in ./workspace (or pip install it in the image).

It keeps state between calls, which is exactly why every request must run
on the same kernel, one after another.
"""

import time

jobs_done: list[str] = []


def run(seconds: float = 2.0) -> str:
    """A slow job: other requests wait in line until it finishes."""
    jobs_done.append("run started")
    time.sleep(seconds)
    jobs_done.append("run finished")
    return f"ran for {seconds} s"


def add(item: str) -> int:
    """A quick job that depends on run() having finished."""
    jobs_done.append(f"add {item}")
    return len(jobs_done)

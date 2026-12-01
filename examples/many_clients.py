#!/usr/bin/env python3
"""Fire many clients at once - over HTTP, TCP and UDP together - and show every one is served.

python examples/many_clients.py --clients 30
"""

from __future__ import annotations

import argparse
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "client"))
from exec_client import HttpExecClient, TcpExecClient, UdpExecClient


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--api-key")
    parser.add_argument("--clients", type=int, default=15)
    arguments = parser.parse_args()

    clients = [
        HttpExecClient(arguments.host, 8000, arguments.api_key),
        TcpExecClient(arguments.host, 8001, arguments.api_key),
        UdpExecClient(arguments.host, 8002, arguments.api_key, timeout_seconds=60),
    ]

    def one_request(number: int) -> tuple[int, str, str, float]:
        client = clients[number % 3]
        result = client.execute(f"import time\ntime.sleep(0.05)\nclient_{number} = {number} ** 2")
        return number, type(client).__name__, result["status"], result["timing"]["queued_ms"]

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=arguments.clients) as pool:
        outcomes = list(pool.map(one_request, range(arguments.clients)))
    elapsed = time.perf_counter() - started

    for number, client_name, status, queued_ms in outcomes:
        print(f"request {number:>3} via {client_name:<14} {status:<6} waited {queued_ms:7.0f} ms in line")

    names = [f"client_{n}" for n in range(arguments.clients)]
    check = clients[1].execute("pass", return_variables=names)
    all_correct = all(check["variables"].get(f"client_{n}") == n**2 for n in range(arguments.clients))
    print(f"\n{arguments.clients} requests served in {elapsed:.2f} s; shared kernel state correct: {all_correct}")
    return 0 if all_correct else 1


if __name__ == "__main__":
    sys.exit(main())

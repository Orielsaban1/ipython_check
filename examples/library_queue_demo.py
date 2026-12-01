#!/usr/bin/env python3
"""Shows the main use case: requests to your library wait for each other, like a queue.

1. Upload examples/my_library/my_library.py into the server's workspace.
2. Send ``my_library.run(2)`` and, while it runs, ``my_library.add('x')``.
3. ``add`` waits in line until ``run`` is done, then sees its work.

    docker compose up -d
    python examples/library_queue_demo.py            # uses HTTP for run, TCP for add
"""

from __future__ import annotations

import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "client"))
from exec_client import HttpExecClient, TcpExecClient


def main() -> int:
    http_client = HttpExecClient("127.0.0.1", 8000)
    tcp_client = TcpExecClient("127.0.0.1", 8001)

    http_client.upload_file(Path(__file__).parent / "my_library" / "my_library.py")
    http_client.execute("import my_library\nmy_library.jobs_done.clear()")

    results: dict[str, dict] = {}
    run_request = threading.Thread(target=lambda: results.update(run=http_client.execute("my_library.run(2)")))
    run_request.start()
    time.sleep(0.2)
    print("sent my_library.run(2) over HTTP; now sending my_library.add('x') over TCP ...")
    results["add"] = tcp_client.execute("my_library.add('x')")
    run_request.join()

    print(f"run -> {results['run']['result']}")
    print(f"add -> {results['add']['result']}  (waited {results['add']['timing']['queued_ms']:.0f} ms in line)")
    print("order on the kernel:", tcp_client.execute("my_library.jobs_done")["result"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

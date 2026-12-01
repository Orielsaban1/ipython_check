"""Running code end to end: client -> real server -> real IPython kernel -> client."""

import threading
import time

import pytest

from exec_client import ExecServerRequestError

LIBRARY_SOURCE = """
import time

calls = []

def run(seconds):
    calls.append("run started")
    time.sleep(seconds)
    calls.append("run finished")
    return "ran"

def add(item):
    calls.append(f"add {item}")
    return len(calls)
"""


# --- success --------------------------------------------------------------------


def test_code_runs_over_every_server(any_live_client):
    result = any_live_client.execute("print('hi')\n6 * 7")
    assert (result["status"], result["stdout"], result["result"]) == ("ok", "hi\n", "42")


def test_variables_go_in_and_come_back_over_every_server(any_live_client):
    result = any_live_client.execute(
        "total = sum(numbers)", variables={"numbers": [1, 2, 3]}, return_variables=["total"]
    )
    assert result["variables"] == {"total": 6}


def test_all_servers_share_one_kernel(http_client, tcp_client, udp_client, unique_name):
    http_client.execute(f"{unique_name} = ['http']")
    tcp_client.execute(f"{unique_name}.append('tcp')")
    assert udp_client.execute(unique_name)["result"] == "['http', 'tcp']"


def test_library_add_waits_for_library_run_across_servers(http_client, tcp_client, udp_client, tmp_path):
    """The main use case: a user library in the kernel; run() and add() arrive together; add() waits."""
    library_file = tmp_path / "queue_demo_library.py"
    library_file.write_text(LIBRARY_SOURCE)
    http_client.upload_file(library_file)
    tcp_client.execute("import queue_demo_library\nqueue_demo_library.calls.clear()")

    results = {}
    run_thread = threading.Thread(target=lambda: results.update(run=tcp_client.execute("queue_demo_library.run(1)")))
    run_thread.start()
    time.sleep(0.3)  # run() is now on the kernel
    results["add"] = udp_client.execute("queue_demo_library.add('x')")
    run_thread.join()

    assert results["run"]["result"] == "'ran'"
    assert results["add"]["result"] == "3"
    assert results["add"]["timing"]["queued_ms"] > 300  # add() really waited in line
    calls = http_client.execute("queue_demo_library.calls")["result"]
    assert calls == "['run started', 'run finished', 'add x']"


def test_twenty_concurrent_clients_all_get_their_own_output(tcp_client):
    results = [None] * 20

    def send(number):
        results[number] = tcp_client.execute(f"import time\ntime.sleep(0.02)\nprint({number})")

    threads = [threading.Thread(target=send, args=(n,)) for n in range(20)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert [result["stdout"] for result in results] == [f"{n}\n" for n in range(20)]


def test_json_job_file_runs_over_http(http_client, tmp_path):
    job_file = tmp_path / "job.json"
    job_file.write_text(
        '{"code": "greeting = f\'hi {who}\'", "variables": {"who": "file"}, "return_variables": ["greeting"]}'
    )
    assert http_client.execute_json_file(job_file)["variables"] == {"greeting": "hi file"}


def test_rich_output_comes_back_as_mime_data(http_client):
    result = http_client.execute("from IPython.display import HTML, display\ndisplay(HTML('<b>bold</b>'))")
    assert result["outputs"][0]["data"]["text/html"] == "<b>bold</b>"


# --- failure --------------------------------------------------------------------


def test_code_error_is_reported_and_the_kernel_keeps_going(any_live_client, unique_name):
    any_live_client.execute(f"{unique_name} = 'kept'")
    failed = any_live_client.execute("1 / 0")
    assert (failed["status"], failed["error"]["ename"]) == ("error", "ZeroDivisionError")
    assert any_live_client.execute(unique_name)["result"] == "'kept'"


def test_timeout_interrupts_the_code_and_keeps_variables(tcp_client, unique_name):
    tcp_client.execute(f"{unique_name} = 1")
    result = tcp_client.execute("import time\nprint('start', flush=True)\ntime.sleep(60)", timeout=1)
    assert (result["status"], result["error"]["ename"]) == ("timeout", "TimeoutError")
    assert "start" in result["stdout"]
    assert tcp_client.execute(unique_name)["result"] == "1"


def test_crashed_kernel_is_restarted_automatically(http_client):
    restarts_before = http_client.kernel_status()["restarts"]
    crashed = http_client.execute("import os\nos._exit(1)")
    assert crashed["status"] == "kernel_died"
    assert http_client.kernel_status()["restarts"] == restarts_before + 1
    assert http_client.execute("1 + 1")["result"] == "2"


def test_invalid_job_is_rejected_over_http_with_422(http_client):
    with pytest.raises(ExecServerRequestError) as raised:
        http_client.execute_job({"code": "1", "variables": {"not valid": 1}})
    assert raised.value.status == 422


@pytest.mark.parametrize("make_client", ["tcp_client", "udp_client"])
def test_invalid_job_is_rejected_over_sockets(request, make_client):
    client = request.getfixturevalue(make_client)
    with pytest.raises(ExecServerRequestError) as raised:
        client.execute_job({"code": "1", "unknown_field": True})
    assert (raised.value.status, raised.value.error_type) == (400, "InvalidRequestMessageError")


def test_output_too_big_for_udp_is_refused_with_advice(udp_client, tcp_client):
    with pytest.raises(ExecServerRequestError, match="use the TCP or HTTP server"):
        udp_client.execute("print('x' * 100_000)")
    assert len(tcp_client.execute("print('x' * 100_000)")["stdout"]) == 100_001  # TCP handles it

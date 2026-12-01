"""Workspace files end to end: upload over HTTP, use them from the real kernel."""

import time

import pytest

from exec_client import ExecServerRequestError
from exec_server.domain.errors import WorkspaceUnavailableError

# --- success --------------------------------------------------------------------


def test_uploaded_file_is_visible_to_the_kernel(http_client, tcp_client, tmp_path):
    data_file = tmp_path / "numbers.csv"
    data_file.write_text("1\n2\n3\n")
    http_client.upload_file(data_file, "data/numbers.csv")
    assert tcp_client.execute("sum(int(x) for x in open('data/numbers.csv'))")["result"] == "6"


def test_edited_module_is_reloaded_without_a_restart(http_client, tmp_path):
    module_file = tmp_path / "hot_reload_module.py"
    module_file.write_text("def version():\n    return 1\n")
    http_client.upload_file(module_file)
    assert http_client.execute("import hot_reload_module\nhot_reload_module.version()")["result"] == "1"

    time.sleep(1.1)  # autoreload compares modification times
    module_file.write_text("def version():\n    return 2\n")
    http_client.upload_file(module_file)
    assert http_client.execute("hot_reload_module.version()")["result"] == "2"


def test_file_can_be_listed_downloaded_and_deleted(http_client, tcp_client, tmp_path):
    note = tmp_path / "note.txt"
    note.write_text("hello")
    http_client.upload_file(note, "notes/note.txt")
    assert "notes/note.txt" in [f["path"] for f in tcp_client.list_files()]
    assert http_client.download_file("notes/note.txt") == b"hello"
    http_client.delete_file("notes/note.txt")
    assert "notes/note.txt" not in [f["path"] for f in http_client.list_files()]


def test_file_written_by_code_can_be_downloaded(http_client):
    http_client.execute("open('made_by_code.txt', 'w').write('from the kernel')")
    assert http_client.download_file("made_by_code.txt") == b"from the kernel"


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize("bad_path", ["../escape.txt", "a/../../escape.txt"])
def test_upload_outside_the_workspace_is_rejected(http_client, tmp_path, bad_path, integration_settings):
    payload = tmp_path / "x.txt"
    payload.write_text("x")
    with pytest.raises(ExecServerRequestError) as raised:
        http_client.upload_file(payload, bad_path)
    assert raised.value.status == 400
    assert not (integration_settings.workspace_dir.parent / "escape.txt").exists()


def test_too_large_upload_is_rejected_and_not_stored(http_client, tmp_path):
    big_file = tmp_path / "too_big.bin"
    big_file.write_bytes(b"x" * (1024 * 1024 + 1))  # the live server allows 1 MB
    with pytest.raises(ExecServerRequestError) as raised:
        http_client.upload_file(big_file)
    assert raised.value.status == 413
    assert "too_big.bin" not in [f["path"] for f in http_client.list_files()]


def test_downloading_a_missing_file_answers_404(http_client):
    with pytest.raises(ExecServerRequestError) as raised:
        http_client.download_file("does/not/exist.txt")
    assert raised.value.status == 404


def test_workspace_that_is_a_file_stops_startup(make_settings, run_server_until_it_fails, tmp_path):
    not_a_folder = tmp_path / "workspace.txt"
    not_a_folder.write_text("x")
    error = run_server_until_it_fails(make_settings(workspace_dir=not_a_folder))
    assert isinstance(error, WorkspaceUnavailableError)

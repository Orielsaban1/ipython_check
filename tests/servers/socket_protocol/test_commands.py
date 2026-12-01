import pytest

from exec_server.domain.errors import InvalidRequestMessageError
from exec_server.servers.socket_protocol.commands import (
    execute_code,
    get_kernel_status,
    interrupt_kernel,
    list_workspace_files,
    ping_server,
    restart_kernel,
    show_settings,
)

pytestmark = pytest.mark.anyio


# --- success --------------------------------------------------------------------


async def test_ping_answers_pong(fake_application_services):
    assert await ping_server(fake_application_services, {}, "r1") == {"message": "pong"}


async def test_execute_runs_code_and_returns_the_wire_format(fake_application_services):
    result = await execute_code(fake_application_services, {"code": "x = 2\nx * 21", "return_variables": ["x"]}, "r1")
    assert (result["status"], result["result"], result["variables"], result["request_id"]) == (
        "ok",
        "42",
        {"x": 2},
        "r1",
    )


async def test_kernel_status_reports_alive(fake_application_services):
    assert (await get_kernel_status(fake_application_services, {}, "r1"))["alive"] is True


async def test_interrupt_and_restart_answer_with_a_message(fake_application_services, fake_kernel):
    assert await interrupt_kernel(fake_application_services, {}, "r1") == {"message": "interrupt sent"}
    assert await restart_kernel(fake_application_services, {}, "r1") == {"message": "kernel restarted"}
    assert (fake_kernel.interrupt_count, fake_kernel.restart_count) == (1, 1)


async def test_list_files_returns_workspace_files(fake_application_services, fake_file_storage):
    fake_file_storage.files["a.txt"] = b"x"
    assert [f["path"] for f in await list_workspace_files(fake_application_services, {}, "r1")] == ["a.txt"]


async def test_show_settings_hides_the_api_key(make_fake_application_services):
    services = make_fake_application_services(api_key="secret")
    assert (await show_settings(services, {}, "r1"))["settings"]["api_key"] == "***"


# --- failure --------------------------------------------------------------------


@pytest.mark.parametrize(
    "arguments, expected_text",
    [
        ({}, "code: Field required"),
        ({"code": "1", "unknown_field": 1}, "unknown_field"),
        ({"code": "1", "timeout": -1}, "timeout"),
    ],
    ids=["missing-code", "unknown-field", "bad-timeout"],
)
async def test_bad_execute_arguments_are_rejected_and_nothing_runs(
    fake_application_services, fake_kernel, arguments, expected_text
):
    with pytest.raises(InvalidRequestMessageError, match=expected_text):
        await execute_code(fake_application_services, arguments, "r1")
    assert fake_kernel.received_cells == []

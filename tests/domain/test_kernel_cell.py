import dataclasses

import pytest

from exec_server.domain.kernel_cell import ExpressionResult, KernelCellReply, KernelCellRequest


def test_cell_request_defaults_to_a_visible_cell_without_expressions():
    request = KernelCellRequest(code="1", timeout_seconds=5)
    assert request.silent is False
    assert dict(request.expressions_to_evaluate) == {}


def test_cell_reply_defaults_have_no_error_and_no_expressions():
    reply = KernelCellReply(succeeded=True)
    assert (reply.execution_count, dict(reply.expression_results), reply.error) == (None, {}, None)


def test_expression_result_holds_text_or_error():
    assert ExpressionResult(succeeded=True, text="'1'").text == "'1'"
    assert ExpressionResult(succeeded=False, error_message="NameError: x").error_message == "NameError: x"


def test_cell_request_cannot_be_changed_after_creation():
    request = KernelCellRequest(code="1", timeout_seconds=5)
    with pytest.raises(dataclasses.FrozenInstanceError):
        request.code = "2"  # type: ignore[misc]
    assert request.code == "1"

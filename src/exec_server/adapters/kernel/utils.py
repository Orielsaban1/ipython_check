"""Stateless translation of Jupyter protocol messages into domain objects."""

from __future__ import annotations

from typing import Any, Final

from exec_server.adapters.kernel import jupyter_messages as message
from exec_server.adapters.kernel.jupyter_messages import (
    RICH_OUTPUT_TYPE_BY_MESSAGE,
    IOPubMessageType,
    KernelExecutionState,
    ReplyStatus,
)
from exec_server.domain.execution_output_collector import ExecutionOutputCollector
from exec_server.domain.execution_result import ErrorDetails, OutputStream
from exec_server.domain.kernel_cell import ExpressionResult, KernelCellReply

DEFAULT_EXCEPTION_NAME: Final = "Error"
ABORTED_EXCEPTION_NAME: Final = "Aborted"

JupyterMessage = dict[str, Any]


def parent_message_id(jupyter_message: JupyterMessage) -> str | None:
    """The id of the request this message answers."""
    parent_id: str | None = jupyter_message.get(message.PARENT_HEADER, {}).get(message.MESSAGE_ID)
    return parent_id


def is_idle_status(message_type: str, content: JupyterMessage) -> bool:
    """True for the IOPub message that says a cell has finished."""
    is_status = message_type == IOPubMessageType.STATUS
    return is_status and content.get(message.EXECUTION_STATE) == KernelExecutionState.IDLE


def copy_output_to_collector(message_type: str, content: JupyterMessage, collector: ExecutionOutputCollector) -> None:
    """Add one IOPub output message (stream, rich output or error) to the collector; ignore the rest."""
    if message_type == IOPubMessageType.STREAM:
        stream = OutputStream(content.get(message.STREAM_NAME, OutputStream.STDOUT))
        collector.add_stream_text(stream, content.get(message.STREAM_TEXT, ""))
    elif message_type in RICH_OUTPUT_TYPE_BY_MESSAGE:
        output_type = RICH_OUTPUT_TYPE_BY_MESSAGE[IOPubMessageType(message_type)]
        collector.add_rich_output(output_type, content.get(message.DATA, {}), content.get(message.METADATA, {}))
    elif message_type == IOPubMessageType.ERROR:
        collector.record_error(
            content.get(message.EXCEPTION_NAME, DEFAULT_EXCEPTION_NAME),
            content.get(message.EXCEPTION_VALUE, ""),
            content.get(message.TRACEBACK, []),
        )


def to_cell_reply(content: JupyterMessage) -> KernelCellReply:
    """A Jupyter ``execute_reply`` as the domain's ``KernelCellReply``."""
    status = content.get(message.STATUS)
    expression_results = {
        name: to_expression_result(value) for name, value in content.get(message.USER_EXPRESSIONS, {}).items()
    }
    error = None
    if status != ReplyStatus.OK:
        default_name = ABORTED_EXCEPTION_NAME if status == ReplyStatus.ABORTED else DEFAULT_EXCEPTION_NAME
        error = ErrorDetails(
            content.get(message.EXCEPTION_NAME, default_name), content.get(message.EXCEPTION_VALUE, "")
        )
    return KernelCellReply(status == ReplyStatus.OK, content.get(message.EXECUTION_COUNT), expression_results, error)


def to_expression_result(value: JupyterMessage) -> ExpressionResult:
    """One evaluated ``user_expression`` as the domain's ``ExpressionResult``."""
    if value.get(message.STATUS) == ReplyStatus.OK:
        return ExpressionResult(succeeded=True, text=value.get(message.DATA, {}).get(message.PLAIN_TEXT))
    exception_name = value.get(message.EXCEPTION_NAME, DEFAULT_EXCEPTION_NAME)
    return ExpressionResult(
        succeeded=False, error_message=f"{exception_name}: {value.get(message.EXCEPTION_VALUE, '')}"
    )


def no_reply_content() -> JupyterMessage:
    """What a cell reports when the kernel never sent its ``execute_reply``."""
    return {
        message.STATUS: ReplyStatus.ERROR,
        message.EXCEPTION_NAME: "NoReply",
        message.EXCEPTION_VALUE: "The kernel sent no execute_reply",
    }

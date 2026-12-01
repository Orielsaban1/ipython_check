from exec_server.adapters.kernel.jupyter_messages import (
    RICH_OUTPUT_TYPE_BY_MESSAGE,
    IOPubMessageType,
    KernelExecutionState,
    ReplyStatus,
)
from exec_server.domain.execution_result import RichOutputType


def test_message_type_values_match_the_jupyter_protocol():
    assert {t.value for t in IOPubMessageType} == {
        "status",
        "stream",
        "execute_result",
        "display_data",
        "update_display_data",
        "error",
    }


def test_idle_and_ok_match_the_jupyter_protocol():
    assert (KernelExecutionState.IDLE, ReplyStatus.OK, ReplyStatus.ABORTED) == ("idle", "ok", "aborted")


def test_every_rich_message_becomes_a_domain_output_type():
    assert RICH_OUTPUT_TYPE_BY_MESSAGE == {
        IOPubMessageType.EXECUTE_RESULT: RichOutputType.EXECUTE_RESULT,
        IOPubMessageType.DISPLAY_DATA: RichOutputType.DISPLAY_DATA,
        IOPubMessageType.UPDATE_DISPLAY_DATA: RichOutputType.DISPLAY_DATA,
    }


def test_streams_and_errors_are_not_rich_outputs():
    assert IOPubMessageType.STREAM not in RICH_OUTPUT_TYPE_BY_MESSAGE
    assert IOPubMessageType.ERROR not in RICH_OUTPUT_TYPE_BY_MESSAGE

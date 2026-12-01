"""Names from the Jupyter messaging protocol that the kernel adapter reads.

https://jupyter-client.readthedocs.io/en/stable/messaging.html
"""

from __future__ import annotations

from enum import StrEnum

from exec_server.domain.execution_result import RichOutputType


class IOPubMessageType(StrEnum):
    STATUS = "status"
    STREAM = "stream"
    EXECUTE_RESULT = "execute_result"
    DISPLAY_DATA = "display_data"
    UPDATE_DISPLAY_DATA = "update_display_data"
    ERROR = "error"


class KernelExecutionState(StrEnum):
    BUSY = "busy"
    IDLE = "idle"  # the cell has finished; all its output has been sent


class ReplyStatus(StrEnum):
    OK = "ok"
    ERROR = "error"
    ABORTED = "aborted"  # skipped because an earlier cell failed


#: IOPub messages that carry a MIME bundle, and the domain type each becomes.
RICH_OUTPUT_TYPE_BY_MESSAGE: dict[IOPubMessageType, RichOutputType] = {
    IOPubMessageType.EXECUTE_RESULT: RichOutputType.EXECUTE_RESULT,
    IOPubMessageType.DISPLAY_DATA: RichOutputType.DISPLAY_DATA,
    IOPubMessageType.UPDATE_DISPLAY_DATA: RichOutputType.DISPLAY_DATA,
}

# Message fields
PARENT_HEADER = "parent_header"
MESSAGE_ID = "msg_id"
MESSAGE_TYPE = "msg_type"
CONTENT = "content"
EXECUTION_STATE = "execution_state"
STATUS = "status"
EXECUTION_COUNT = "execution_count"
USER_EXPRESSIONS = "user_expressions"
DATA = "data"
METADATA = "metadata"
STREAM_NAME = "name"
STREAM_TEXT = "text"
EXCEPTION_NAME = "ename"
EXCEPTION_VALUE = "evalue"
TRACEBACK = "traceback"

PLAIN_TEXT = "text/plain"

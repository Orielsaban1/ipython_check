"""``JsonSocketClient`` - the JSON command protocol shared by the TCP and UDP clients.

Children implement ``_exchange``: send one encoded request, return the encoded reply.
"""

from __future__ import annotations

import json
from abc import abstractmethod
from typing import Any

from exec_client.base_client import ExecClient
from exec_client.constants import TEXT_ENCODING, Command, MessageField
from exec_client.utils import new_request_id, request_error_from_socket_reply


class JsonSocketClient(ExecClient):
    def _send_command(self, command: Command, arguments: dict[str, Any]) -> Any:
        message: dict[str, Any] = {
            MessageField.COMMAND: command,
            MessageField.REQUEST_ID: new_request_id(),
            **arguments,
        }
        if self.api_key:
            message[MessageField.API_KEY] = self.api_key
        reply = json.loads(self._exchange(json.dumps(message).encode(TEXT_ENCODING)))
        if not reply.get(MessageField.OK):
            raise request_error_from_socket_reply(reply.get(MessageField.ERROR, {}))
        return reply[MessageField.RESULT]

    @abstractmethod
    def _exchange(self, request: bytes) -> bytes:
        """Send one encoded request; return the encoded reply."""

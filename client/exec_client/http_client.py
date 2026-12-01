"""``HttpExecClient`` - talks to the HTTP server; also the only client that moves files."""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

from exec_client.base_client import ExecClient
from exec_client.constants import (
    ACCEPT_HEADER,
    API_KEY_HEADER,
    CONTENT_TYPE_HEADER,
    EXECUTE_FILE_ROUTE,
    FILES_ROUTE,
    HTTP_ROUTE_BY_COMMAND,
    JSON_MEDIA_TYPE,
    TEXT_ENCODING,
    UPLOAD_PATH_FIELD,
    Command,
    HttpMethod,
)
from exec_client.utils import encode_multipart_form, request_error_from_http


class HttpExecClient(ExecClient):
    @property
    def base_url(self) -> str:
        return f"http://{self.host}:{self.port}"

    # ------------------------------------------------------------- files --
    def upload_file(self, local_path: str | os.PathLike[str], workspace_path: str | None = None) -> dict[str, Any]:
        fields = {UPLOAD_PATH_FIELD: workspace_path} if workspace_path else {}
        body, content_type = encode_multipart_form(Path(local_path), fields)
        return dict(self._request(HttpMethod.POST, FILES_ROUTE, body, content_type))

    def download_file(self, workspace_path: str) -> bytes:
        content: bytes = self._request(HttpMethod.GET, f"{FILES_ROUTE}/{workspace_path}", raw_response=True)
        return content

    def delete_file(self, workspace_path: str) -> dict[str, Any]:
        return dict(self._request(HttpMethod.DELETE, f"{FILES_ROUTE}/{workspace_path}"))

    def execute_json_file(self, job_file: str | os.PathLike[str]) -> dict[str, Any]:
        body, content_type = encode_multipart_form(Path(job_file), {})
        return dict(self._request(HttpMethod.POST, EXECUTE_FILE_ROUTE, body, content_type))

    # --------------------------------------------------------- transport --
    def _send_command(self, command: Command, arguments: dict[str, Any]) -> Any:
        method, route = HTTP_ROUTE_BY_COMMAND[command]
        body = json.dumps(arguments).encode(TEXT_ENCODING) if method is HttpMethod.POST and arguments else None
        return self._request(method, route, body, JSON_MEDIA_TYPE if body else None)

    def _request(
        self,
        method: HttpMethod,
        route: str,
        body: bytes | None = None,
        content_type: str | None = None,
        raw_response: bool = False,
    ) -> Any:
        headers = {ACCEPT_HEADER: JSON_MEDIA_TYPE}
        if self.api_key:
            headers[API_KEY_HEADER] = self.api_key
        if content_type:
            headers[CONTENT_TYPE_HEADER] = content_type
        request = urllib.request.Request(self.base_url + route, data=body, method=method, headers=headers)
        try:
            with urllib.request.urlopen(request, timeout=self.timeout_seconds) as response:
                content = response.read()
        except urllib.error.HTTPError as error:
            raise request_error_from_http(error) from None
        if raw_response:
            return content
        return json.loads(content) if content else None

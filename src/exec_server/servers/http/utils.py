"""Stateless helpers for the HTTP transport."""

from __future__ import annotations

import mimetypes
import socket
from collections.abc import AsyncIterator
from pathlib import PurePosixPath

from fastapi import UploadFile

from exec_server.servers.http.constants import (
    ATTACHMENT_DISPOSITION,
    DEFAULT_DOWNLOAD_MEDIA_TYPE,
    IPV6_ADDRESS_SEPARATOR,
    UPLOAD_CHUNK_BYTES,
    Header,
)
from exec_server.servers.shared.json_schemas import ExecuteRequestBody, ExecuteResponseBody
from exec_server.services.application_services import ApplicationServices


async def read_upload_in_chunks(upload: UploadFile, chunk_bytes: int = UPLOAD_CHUNK_BYTES) -> AsyncIterator[bytes]:
    """Stream an uploaded file without loading it into memory at once."""
    while chunk := await upload.read(chunk_bytes):
        yield chunk


async def run_execute_request(
    body: ExecuteRequestBody, services: ApplicationServices, request_id: str
) -> ExecuteResponseBody:
    """Run an execute request on the kernel and shape the HTTP response body."""
    result = await services.code_executor.run_code_on_kernel(body.to_code_execution_job(), request_id)
    return ExecuteResponseBody.from_execution_result(result)


def download_headers(relative_path: str, size_bytes: int) -> dict[str, str]:
    """Headers that make a browser save the file under its own name."""
    file_name = PurePosixPath(relative_path).name
    return {
        Header.CONTENT_DISPOSITION: ATTACHMENT_DISPOSITION.format(file_name=file_name),
        Header.CONTENT_LENGTH: str(size_bytes),
    }


def guess_media_type(relative_path: str) -> str:
    return mimetypes.guess_type(PurePosixPath(relative_path).name)[0] or DEFAULT_DOWNLOAD_MEDIA_TYPE


def socket_family_for_host(bind_host: str) -> socket.AddressFamily:
    """IPv6 for addresses like "::1", IPv4 otherwise."""
    return socket.AF_INET6 if IPV6_ADDRESS_SEPARATOR in bind_host else socket.AF_INET

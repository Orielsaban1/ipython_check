"""Workspace files: list, upload, download, delete."""

from __future__ import annotations

from http import HTTPStatus

from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import StreamingResponse

from exec_server.servers.http.constants import Route, Tag
from exec_server.servers.http.dependencies import get_application_services
from exec_server.servers.http.utils import download_headers, guess_media_type, read_upload_in_chunks
from exec_server.servers.shared.json_schemas import MessageBody, WorkspaceFileBody
from exec_server.services.application_services import ApplicationServices

router = APIRouter(prefix=Route.FILES_PREFIX, tags=[Tag.FILES])


@router.get("", response_model=list[WorkspaceFileBody])
async def list_workspace_files(
    services: ApplicationServices = Depends(get_application_services),
) -> list[WorkspaceFileBody]:
    return [WorkspaceFileBody.from_stored_file(f) for f in await services.file_manager.list_files()]


@router.post("", response_model=WorkspaceFileBody, status_code=HTTPStatus.CREATED)
async def upload_workspace_file(
    file: UploadFile = File(...),
    path: str | None = Form(None, description="Destination inside the workspace; defaults to the file name"),
    services: ApplicationServices = Depends(get_application_services),
) -> WorkspaceFileBody:
    """Upload or overwrite a file. With autoreload, edited modules apply on the next run."""
    stored = await services.file_manager.upload_file(path or file.filename or "", read_upload_in_chunks(file))
    return WorkspaceFileBody.from_stored_file(stored)


@router.get(Route.FILE_PATH)
async def download_workspace_file(
    file_path: str, services: ApplicationServices = Depends(get_application_services)
) -> StreamingResponse:
    file_info, content_chunks = await services.file_manager.open_file_for_download(file_path)
    return StreamingResponse(
        content_chunks,
        media_type=guess_media_type(file_info.relative_path),
        headers=download_headers(file_info.relative_path, file_info.size_bytes),
    )


@router.delete(Route.FILE_PATH, response_model=MessageBody)
async def delete_workspace_file(
    file_path: str, services: ApplicationServices = Depends(get_application_services)
) -> MessageBody:
    await services.file_manager.delete_file(file_path)
    return MessageBody(message=f"deleted {file_path}")

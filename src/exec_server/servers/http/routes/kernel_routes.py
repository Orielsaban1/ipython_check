"""Kernel control: status, interrupt, restart."""

from __future__ import annotations

from fastapi import APIRouter, Depends

from exec_server.servers.http.constants import Route, Tag
from exec_server.servers.http.dependencies import get_application_services
from exec_server.servers.shared.json_schemas import KernelStatusBody, MessageBody
from exec_server.services.application_services import ApplicationServices

router = APIRouter(prefix=Route.KERNEL_PREFIX, tags=[Tag.KERNEL])


@router.get(Route.KERNEL_STATUS, response_model=KernelStatusBody)
async def show_kernel_status(services: ApplicationServices = Depends(get_application_services)) -> KernelStatusBody:
    return KernelStatusBody.from_status_report(await services.kernel_manager.get_kernel_status())


@router.post(Route.KERNEL_INTERRUPT, response_model=MessageBody)
async def interrupt_running_code(services: ApplicationServices = Depends(get_application_services)) -> MessageBody:
    """Ctrl-C the running cell. Variables are kept."""
    await services.kernel_manager.interrupt_running_code()
    return MessageBody(message="interrupt sent")


@router.post(Route.KERNEL_RESTART, response_model=MessageBody)
async def restart_kernel_when_idle(services: ApplicationServices = Depends(get_application_services)) -> MessageBody:
    """Fresh kernel (all variables cleared). Waits for the running cell first."""
    await services.kernel_manager.restart_kernel_when_idle()
    return MessageBody(message="kernel restarted")

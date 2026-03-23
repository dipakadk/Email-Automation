from fastapi import APIRouter

from src.core.exceptions import ServiceAlreadyRunningError, ServiceNotRunningError
from src.schemas.service import ServiceStartRequest, ServiceStatusResponse
from src.workers.email_worker import EmailWorkerManager

router = APIRouter()
worker_manager = EmailWorkerManager()


@router.post("/start", response_model=ServiceStatusResponse)
async def start_service(payload: ServiceStartRequest):
    if worker_manager.is_running():
        raise ServiceAlreadyRunningError()

    await worker_manager.start(interval=payload.interval)

    return ServiceStatusResponse(
        running=True,
        message="Email service started successfully.",
        interval=payload.interval,
    )


@router.post("/stop", response_model=ServiceStatusResponse)
async def stop_service():
    if not worker_manager.is_running():
        raise ServiceNotRunningError()

    await worker_manager.stop()

    return ServiceStatusResponse(
        running=False,
        message="Email service stopped.",
    )


@router.get("/status", response_model=ServiceStatusResponse)
def service_status():
    running = worker_manager.is_running()

    return ServiceStatusResponse(
        running=running,
        message="Service is running." if running else "Service is stopped.",
    )
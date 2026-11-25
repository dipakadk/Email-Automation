from fastapi import APIRouter

from src.api import applicants, service, interview

api_router = APIRouter()

api_router.include_router(
    service.router,
    prefix="/service",
    tags=["Service"],
)

api_router.include_router(
    applicants.router,
    prefix="/applicants",
    tags=["Applicants"],
)


api_router.include_router(
    interview.router,
    prefix="/interview",
    tags=["Interview"],
)


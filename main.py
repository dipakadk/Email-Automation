from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from src.routes.router import api_router
from src.core.config.settings import get_settings
from src.db.database import create_table
from src.utils.logging import setup_logger, get_logger

settings = get_settings()
setup_logger()
logger = get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("Starting up application", app_title=settings.APP_TITLE, version=settings.APP_VERSION)
    create_table()
    logger.info("Database tables initialized")
    yield
    logger.info("Shutting down application")


def create_app() -> FastAPI:
    app = FastAPI(
        title=settings.APP_TITLE,
        version=settings.APP_VERSION,
        description="Palmmind Email Automation API",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.ALLOWED_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    app.include_router(api_router, prefix="/api")
    logger.info("Application created", routes=len(app.routes))

    return app


app = create_app()


if __name__ == "__main__":
    logger.info("Launching uvicorn server", host="0.0.0.0", port=8000)
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )
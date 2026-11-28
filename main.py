
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
import uvicorn

from src.routes.router import api_router
from src.core.config.settings import get_settings
from src.db.database import create_table
from src.utils.logging import setup_logger, get_logger

# Import Gmail Watch initialization
from src.api.service import initialize_gmail_watch


settings = get_settings()

setup_logger()
logger = get_logger("app")


@asynccontextmanager
async def lifespan(app: FastAPI):

    logger.info(
        "Starting up application",
        app_title=settings.APP_TITLE,
        version=settings.APP_VERSION
    )

    # Initialize database
    create_table()

    logger.info("Database tables initialized")

    # Initialize Gmail Watch
    try:
        watch_response = await initialize_gmail_watch()

        logger.info(
            "Gmail Watch initialized successfully",
            history_id=watch_response.get("historyId"),
            expiration=watch_response.get("expiration")
        )

    except Exception as e:
        logger.exception(
            "Gmail Watch initialization failed",
            error=str(e)
        )

        # Application continues running.
        # Gmail Watch will need to be initialized successfully
        # before Gmail notifications can be processed.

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

    logger.info(
        "Application created",
        routes=len(app.routes)
    )

    return app


app = create_app()


if __name__ == "__main__":

    logger.info(
        "Launching uvicorn server",
        host="0.0.0.0",
        port=8000
    )

    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info",
    )

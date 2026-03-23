import asyncio
import logging

from src.core.config.settings import get_settings
from src.services.email_services import EmailService

logger = logging.getLogger(__name__)
settings = get_settings()


class EmailWorkerManager:
    """
    Fully async email worker using asyncio task.
    """

    def __init__(self):
        self._task: asyncio.Task | None = None
        self._running = False

        self._gmail = EmailService(
            server=settings.GMAIL_IMAP_SERVER,
            username=settings.GMAIL_EMAIL,
            password=settings.GMAIL_PASSWORD,
        )
        self._zoho = EmailService(
            server=settings.ZOHO_IMAP_SERVER,
            username=settings.ZOHO_EMAIL,
            password=settings.ZOHO_PASSWORD,
        )

    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    async def start(self, interval: int = settings.DEFAULT_POLL_INTERVAL) -> None:
        if self.is_running():
            logger.warning("Email worker already running.")
            return

        self._running = True
        self._task = asyncio.create_task(self._run(interval))
        logger.info("Email worker started (interval=%ds)", interval)

    async def stop(self) -> None:
        self._running = False

        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass

        logger.info("Email worker stopped.")

    async def _run(self, interval: int) -> None:
        try:
            self._gmail.connect()
            self._zoho.connect()

            while self._running:
                try:
                    await self._gmail.fetch_unseen()
                    await self._zoho.fetch_unseen()
                except Exception:
                    logger.exception("Error during email fetch cycle.")

                await asyncio.sleep(interval)

        except asyncio.CancelledError:
            logger.info("Email worker cancelled.")

        finally:
            self._gmail.logout()
            self._zoho.logout()
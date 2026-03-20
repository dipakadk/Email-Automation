import logging
import threading

from src.core.config.settings import get_settings
from src.services.email_services import EmailService

logger = logging.getLogger(__name__)
settings = get_settings()


class EmailWorkerManager:
    """
    Manages a single background thread that polls Gmail and Zoho
    for unseen emails on a configurable interval.

    Thread-safe: uses threading.Event for stop signalling and a
    lock to guard the running flag.
    """

    def __init__(self):
        self._stop_event = threading.Event()
        self._thread: threading.Thread | None = None
        self._lock = threading.Lock()

        # Match EmailService.__init__(server, username, password)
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
        with self._lock:
            return self._thread is not None and self._thread.is_alive()

    def start(self, interval: int = settings.DEFAULT_POLL_INTERVAL) -> None:
        with self._lock:
            self._stop_event.clear()
            self._thread = threading.Thread(
                target=self._run,
                args=(interval,),
                daemon=True,
                name="email-worker",
            )
            self._thread.start()
        logger.info("Email worker started (interval=%ds)", interval)

    def stop(self) -> None:
        self._stop_event.set()
        with self._lock:
            if self._thread:
                self._thread.join(timeout=5)
                self._thread = None
        logger.info("Email worker stopped.")

    def _run(self, interval: int) -> None:
        try:
            self._gmail.connect()
            self._zoho.connect()
            while not self._stop_event.is_set():
                try:
                    self._gmail.fetch_unseen()
                    self._zoho.fetch_unseen()
                except Exception:
                    logger.exception("Error during email fetch cycle.")
                # Wait for interval or until stop is signalled
                self._stop_event.wait(timeout=interval)
        finally:
            self._gmail.logout()
            self._zoho.logout()
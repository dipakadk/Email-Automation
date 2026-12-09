import asyncio
import base64
import json
import os
from collections import deque
from email.utils import parseaddr
from pathlib import Path

from fastapi import APIRouter, Request, HTTPException

from src.core.config.settings import get_settings
from src.services.attachment_parser import AttachmentParserService
from src.services.email_services import EmailService
from src.services.gmail_services import GmailClient
from src.utils.logging import get_logger


logger = get_logger(__name__)
router = APIRouter()
settings = get_settings()


# --------------------------------------------------
# SERVICE INITIALIZATION
# --------------------------------------------------

gmail_client = GmailClient()
gmail_attachment_parser = AttachmentParserService()
gmail_email_service = EmailService()


# --------------------------------------------------
# TUNABLES
# --------------------------------------------------

# Hard cap for one email (LLM calls + DB + sending).
MESSAGE_TIMEOUT_SECONDS = int(os.getenv("GMAIL_MESSAGE_TIMEOUT_SECONDS", "300"))

# A failing email is retried this many times in total, then skipped.
MAX_ATTEMPTS_PER_MESSAGE = int(os.getenv("GMAIL_MAX_ATTEMPTS", "3"))

# Optional safety net: every N seconds, reprocess UNREAD inbox mail
# (picks up emails that failed earlier). 0 = disabled (default).
SWEEP_INTERVAL_SECONDS = int(os.getenv("GMAIL_SWEEP_INTERVAL_SECONDS", "0"))


# --------------------------------------------------
# HISTORY CHECKPOINT (persisted to a local file)
# Replace with a DB table if you run multiple instances.
# --------------------------------------------------

_CHECKPOINT_FILE = Path(
    os.getenv("GMAIL_CHECKPOINT_FILE", ".gmail_history_checkpoint.json")
)


def _load_checkpoint() -> str | None:
    try:
        if _CHECKPOINT_FILE.exists():
            data = json.loads(_CHECKPOINT_FILE.read_text())
            value = str(data.get("history_id", "")).strip()
            return value or None
    except Exception:
        logger.exception("gmail_checkpoint_load_failed")
    return None


def _save_checkpoint(history_id: str) -> None:
    try:
        tmp = _CHECKPOINT_FILE.with_suffix(".tmp")
        tmp.write_text(json.dumps({"history_id": str(history_id)}))
        tmp.replace(_CHECKPOINT_FILE)  # atomic
    except Exception:
        logger.exception("gmail_checkpoint_save_failed")


_gmail_last_history_id: str | None = _load_checkpoint()


def _set_checkpoint(history_id: str) -> None:
    global _gmail_last_history_id
    _gmail_last_history_id = str(history_id)
    _save_checkpoint(_gmail_last_history_id)


# --------------------------------------------------
# INITIALIZE GMAIL WATCH
# --------------------------------------------------

async def initialize_gmail_watch():
    access_token = await gmail_client.get_access_token()

    topic_name = settings.GMAIL_PUBSUB_TOPIC
    if not topic_name:
        raise ValueError("GMAIL_PUBSUB_TOPIC is not configured in .env")

    watch_response = await gmail_client.start_gmail_watch(
        access_token=access_token,
        topic_name=topic_name,
    )

    watch_history_id = str(watch_response.get("historyId", "")).strip()

    # Only seed if we have no checkpoint, so mail received while the
    # server was down is still picked up after a restart.
    if watch_history_id and not _gmail_last_history_id:
        _set_checkpoint(watch_history_id)
        logger.info("gmail_checkpoint_initialized", history_id=watch_history_id)

    return watch_response


# --------------------------------------------------
# BACKGROUND WORKER STATE
# --------------------------------------------------

_wake = asyncio.Event()
_pending_history_id = 0
_seen_pubsub_ids: deque[str] = deque(maxlen=2000)
_attempts: dict[str, int] = {}


async def gmail_worker() -> None:
    """
    Single background consumer. Started once from main.py's lifespan.
    Bursts of notifications are coalesced into one run, and emails are
    processed strictly one at a time (friendly to a local Ollama).
    """
    logger.info("gmail_worker_started", sweep_interval=SWEEP_INTERVAL_SECONDS)
    while True:
        timeout = SWEEP_INTERVAL_SECONDS or None
        try:
            await asyncio.wait_for(_wake.wait(), timeout=timeout)
            woke = True
        except asyncio.TimeoutError:
            woke = False

        if woke:
            _wake.clear()
            target = str(_pending_history_id)
            try:
                await _process_up_to(target)
            except Exception:
                logger.exception("gmail_worker_run_failed", target=target)
        else:
            try:
                await _sweep_unread()
            except Exception:
                logger.exception("gmail_worker_sweep_failed")


async def _process_up_to(notification_history_id: str) -> None:
    start_history_id = _gmail_last_history_id

    if start_history_id and int(notification_history_id) <= int(start_history_id):
        logger.info(
            "gmail_stale_notification_skipped",
            notification_history_id=notification_history_id,
            checkpoint=start_history_id,
        )
        return

    access_token = await gmail_client.get_access_token()
    account_id = await gmail_client.get_account_id()

    if not start_history_id:
        logger.error(
            "gmail_history_checkpoint_missing_using_unread_recovery",
            history_id=notification_history_id,
        )
        message_ids = await gmail_client.list_unread_message_ids(access_token)
    else:
        try:
            message_ids = await gmail_client.get_history_message_ids(
                start_history_id, access_token
            )
        except ValueError:
            logger.exception(
                "gmail_history_expired_using_unread_recovery",
                old_checkpoint=start_history_id,
                new_checkpoint=notification_history_id,
            )
            message_ids = await gmail_client.list_unread_message_ids(access_token)

    logger.info(
        "gmail_new_messages_found",
        count=len(message_ids),
        message_ids=message_ids,
    )

    for message_id in message_ids:
        await _run_message(message_id, account_id, access_token)

    # One bad email never blocks the rest, so the checkpoint always advances.
    _set_checkpoint(notification_history_id)
    logger.info("gmail_history_checkpoint_updated", history_id=notification_history_id)


async def _sweep_unread() -> None:
    access_token = await gmail_client.get_access_token()
    account_id = await gmail_client.get_account_id()
    message_ids = await gmail_client.list_unread_message_ids(access_token)
    logger.info("gmail_sweep_unread_found", count=len(message_ids))
    for message_id in message_ids:
        await _run_message(message_id, account_id, access_token)


async def _run_message(message_id: str, account_id: str, access_token: str) -> None:
    """Timeout + retry-cap wrapper around one email."""
    if _attempts.get(message_id, 0) >= MAX_ATTEMPTS_PER_MESSAGE:
        logger.error("gmail_message_max_attempts_reached", message_id=message_id)
        return

    try:
        await asyncio.wait_for(
            _handle_message(message_id, account_id, access_token),
            timeout=MESSAGE_TIMEOUT_SECONDS,
        )
        _attempts.pop(message_id, None)
    except asyncio.TimeoutError:
        _attempts[message_id] = _attempts.get(message_id, 0) + 1
        logger.error(
            "gmail_message_timeout",
            message_id=message_id,
            attempt=_attempts[message_id],
        )
    except Exception:
        _attempts[message_id] = _attempts.get(message_id, 0) + 1
        logger.exception(
            "gmail_message_processing_error",
            message_id=message_id,
            attempt=_attempts[message_id],
        )


async def _handle_message(message_id: str, account_id: str, access_token: str) -> None:
    meta = await gmail_client.get_message_meta(
        account_id, "INBOX", message_id, access_token
    )
    if meta is None:
        logger.warning("invalid_gmail_message_id", message_id=message_id)
        return

    if str(meta.get("status", "0")) == "1":  # already read
        logger.info("duplicate_gmail_message_skipped", message_id=message_id)
        return

    sender_name, sender_email = parseaddr(meta.get("from", ""))
    subject = meta.get("subject", "No Subject")

    body = await gmail_client.get_message_body(
        account_id, message_id, access_token, folder_id="INBOX"
    )
    raw_attachments = await gmail_client.get_attachments_as_bytes(
        account_id, "INBOX", message_id, access_token
    )

    attachments = []
    for att in raw_attachments:
        parsed = gmail_attachment_parser.extract_attachment_text(
            att["name"], att["bytes"]
        )
        attachments.append(
            {
                "filename": att["name"],
                "text": parsed["text"],
                "urls": parsed["urls"],
                "payload": att["bytes"],
            }
        )

    logger.info(
        "gmail_email_details",
        message_id=message_id,
        sender_name=sender_name,
        sender_email=sender_email,
        subject=subject,
        attachment_count=len(attachments),
        body_preview=body[:300],
    )

    await gmail_email_service.process_email(
        {
            "subject": subject,
            "body": body,
            "sender_email": (sender_email or "").lower().strip(),
            "sender_name": sender_name,
            "attachments": attachments,
            "message_id": message_id,
            "folder_id": "INBOX",
            "account_id": account_id,
            "access_token": access_token,
            "mail_client": gmail_client,
        }
    )

    if not await gmail_client.mark_as_read(account_id, message_id, access_token):
        logger.warning("gmail_mark_as_read_failed", message_id=message_id)

    logger.info("gmail_email_processed", message_id=message_id, subject=subject)


# --------------------------------------------------
# GMAIL PUB/SUB WEBHOOK: validate, enqueue, ack immediately
# --------------------------------------------------

@router.post("/gmail")
async def start_service(request: Request):
    global _pending_history_id

    try:
        envelope = await request.json()

        message = envelope.get("message", {})
        encoded_data = message.get("data")
        if not encoded_data:
            raise HTTPException(status_code=400, detail="Missing Pub/Sub message data")

        decoded = base64.urlsafe_b64decode(
            encoded_data + "=" * (-len(encoded_data) % 4)
        )
        notification = json.loads(decoded.decode("utf-8"))

        history_id = str(notification.get("historyId", "")).strip()
        if not history_id:
            raise HTTPException(status_code=400, detail="Missing Gmail historyId")

        logger.info(
            "gmail_notification_received",
            email=notification.get("emailAddress"),
            history_id=history_id,
        )

        # Pub/Sub redelivery of the exact same message
        pubsub_id = str(message.get("messageId", ""))
        if pubsub_id and pubsub_id in _seen_pubsub_ids:
            return {"status": "duplicate"}
        if pubsub_id:
            _seen_pubsub_ids.append(pubsub_id)

        # Already covered by the checkpoint
        if _gmail_last_history_id and int(history_id) <= int(_gmail_last_history_id):
            return {"status": "stale"}

        _pending_history_id = max(_pending_history_id, int(history_id))
        _wake.set()

        return {"status": "accepted"}

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("gmail_webhook_error", error=str(e))
        # 400 so Pub/Sub doesn't retry a malformed payload forever
        raise HTTPException(status_code=400, detail=str(e))
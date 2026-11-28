import asyncio
import base64
import json
import os
from email.utils import parseaddr
from pathlib import Path

from fastapi import APIRouter, Request, HTTPException

from src.core.config.settings import get_settings
from src.services.attachment_parser import AttachmentParserService
from src.services.email_services import EmailService
from src.services.zoho_services import ZohoClient
from src.services.gmail_services import GmailClient
from src.utils.logging import get_logger


logger = get_logger(__name__)
router = APIRouter()
settings = get_settings()


# --------------------------------------------------
# SERVICE INITIALIZATION
# --------------------------------------------------

zoho_client = ZohoClient()
email_service = EmailService()
attachment_parser = AttachmentParserService()

gmail_client = GmailClient()
gmail_attachment_parser = AttachmentParserService()
gmail_email_service = EmailService()


# --------------------------------------------------
# PROCESSING LOCKS
# --------------------------------------------------

_gmail_processing_ids = set()
_gmail_processing_lock = asyncio.Lock()

# Serializes notifications in this application instance.
_gmail_webhook_lock = asyncio.Lock()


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
# GMAIL PUB/SUB WEBHOOK
# --------------------------------------------------

@router.post("/gmail")
async def start_service(request: Request):

    try:
        envelope = await request.json()

        logger.info("GMAIL_PUBSUB_WEBHOOK_RECEIVED", payload=envelope)

        # ------------------------------------------
        # EXTRACT PUB/SUB MESSAGE
        # ------------------------------------------

        message = envelope.get("message", {})
        encoded_data = message.get("data")

        if not encoded_data:
            raise HTTPException(
                status_code=400,
                detail="Missing Pub/Sub message data",
            )

        decoded_data = base64.urlsafe_b64decode(
            encoded_data + "=" * (-len(encoded_data) % 4)
        )
        gmail_notification = json.loads(decoded_data.decode("utf-8"))

        email_address = (
            gmail_notification.get("emailAddress", "").lower().strip()
        )
        notification_history_id = str(
            gmail_notification.get("historyId", "")
        ).strip()

        logger.info(
            "gmail_notification_received",
            email=email_address,
            history_id=notification_history_id,
        )

        if not notification_history_id:
            raise HTTPException(
                status_code=400,
                detail="Missing Gmail historyId",
            )

        # ------------------------------------------
        # SERIALIZE WEBHOOK PROCESSING
        # ------------------------------------------

        async with _gmail_webhook_lock:

            start_history_id = _gmail_last_history_id

            # No checkpoint: bootstrap from this notification and ack.
            if not start_history_id:
                logger.warning(
                    "gmail_history_checkpoint_missing_bootstrapping",
                    history_id=notification_history_id,
                )
                _set_checkpoint(notification_history_id)
                return {
                    "status": "success",
                    "message": "Checkpoint initialized",
                    "processed_messages": 0,
                }

            # Stale / duplicate notification: ack and skip.
            if int(notification_history_id) <= int(start_history_id):
                logger.info(
                    "gmail_stale_notification_skipped",
                    notification_history_id=notification_history_id,
                    checkpoint=start_history_id,
                )
                return {
                    "status": "success",
                    "message": "Stale notification ignored",
                    "processed_messages": 0,
                }

            access_token = await gmail_client.get_access_token()
            account_id = await gmail_client.get_account_id()

            # --------------------------------------
            # FETCH NEW EMAIL MESSAGE IDS
            # --------------------------------------

            try:
                message_ids = await gmail_client.get_history_message_ids(
                    start_history_id,
                    access_token,
                )
            except ValueError:
                # History expired (404). Reset and ack so Pub/Sub stops retrying.
                logger.error(
                    "gmail_history_expired_resetting_checkpoint",
                    old_checkpoint=start_history_id,
                    new_checkpoint=notification_history_id,
                )
                _set_checkpoint(notification_history_id)
                return {
                    "status": "success",
                    "message": "History expired; checkpoint reset",
                    "processed_messages": 0,
                }

            logger.info(
                "gmail_new_messages_found",
                count=len(message_ids),
                message_ids=message_ids,
            )

            # --------------------------------------
            # PROCESS EACH EMAIL
            # --------------------------------------

            for message_id in message_ids:

                async with _gmail_processing_lock:
                    if message_id in _gmail_processing_ids:
                        logger.info(
                            "duplicate_gmail_webhook_blocked",
                            message_id=message_id,
                        )
                        continue
                    _gmail_processing_ids.add(message_id)

                try:
                    meta = await gmail_client.get_message_meta(
                        account_id, "INBOX", message_id, access_token
                    )

                    if meta is None:
                        logger.warning(
                            "invalid_gmail_message_id", message_id=message_id
                        )
                        continue

                    if str(meta.get("status", "0")) == "1":
                        logger.info(
                            "duplicate_gmail_message_skipped",
                            message_id=message_id,
                        )
                        continue

                    sender_name, sender_email = parseaddr(meta.get("from", ""))
                    subject = meta.get("subject", "No Subject")

                    body = await gmail_client.get_message_body(
                        account_id,
                        message_id,
                        access_token,
                        folder_id="INBOX",
                    )
                    print("======"*100)
                    logger.info(
                    "gmail_email_details",
                    message_id=message_id,
                    sender_name=sender_name,
                    sender_email=sender_email,
                    subject=subject,
                    body_preview=body[:300],
                    # attachment_count=len(raw_attachments),
                )

                    raw_attachments = (
                        await gmail_client.get_attachments_as_bytes(
                            account_id, "INBOX", message_id, access_token
                        )
                    )

                    attachments = []
                    for attachment in raw_attachments:
                        name = attachment["name"]
                        file_bytes = attachment["bytes"]

                        parsed = gmail_attachment_parser.extract_attachment_text(
                            name, file_bytes
                        )
                        attachments.append(
                            {
                                "filename": name,
                                "text": parsed["text"],
                                "urls": parsed["urls"],
                                "payload": file_bytes,
                            }
                        )

                    await gmail_email_service.process_email(
                        {
                            "subject": subject,
                            "body": body,
                            "sender_email": (
                                sender_email or email_address
                            ).lower().strip(),
                            "sender_name": sender_name,
                            "attachments": attachments,
                            "message_id": message_id,
                            "folder_id": "INBOX",
                            "account_id": account_id,
                            "access_token": access_token,
                            "zoho_client": gmail_client,
                        }
                    )

                    marked = await gmail_client.mark_as_read(
                        account_id, message_id, access_token
                    )
                    if not marked:
                        logger.warning(
                            "gmail_mark_as_read_failed", message_id=message_id
                        )

                    logger.info(
                        "gmail_email_processed",
                        message_id=message_id,
                        subject=subject,
                    )

                except Exception:
                    logger.exception(
                        "gmail_message_processing_error",
                        message_id=message_id,
                    )
                    # Checkpoint is not advanced, so the next webhook retries.
                    raise

                finally:
                    async with _gmail_processing_lock:
                        _gmail_processing_ids.discard(message_id)

            # --------------------------------------
            # UPDATE HISTORY CHECKPOINT
            # --------------------------------------

            _set_checkpoint(notification_history_id)

            logger.info(
                "gmail_history_checkpoint_updated",
                history_id=notification_history_id,
            )

        return {
            "status": "success",
            "message": "Gmail webhook processed",
            "processed_messages": len(message_ids),
        }

    except HTTPException:
        raise

    except Exception as e:
        logger.exception("gmail_webhook_error", error=str(e))
        raise HTTPException(status_code=500, detail=str(e))
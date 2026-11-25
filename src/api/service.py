import asyncio
import json

from fastapi import APIRouter, Request

from src.core.config.settings import get_settings
from src.services.attachment_parser import AttachmentParserService
from src.services.email_services import EmailService
from src.services.zoho_services import ZohoClient
from src.utils.logging import get_logger

logger = get_logger(__name__)
router = APIRouter()
settings = get_settings()

zoho_client = ZohoClient()
email_service = EmailService()
attachment_parser = AttachmentParserService()

# ── In-memory deduplication lock ───────────────────────────────────────────── #
# Stores message IDs that are currently being processed or have been processed
# within this server process lifetime.
# This prevents duplicate Zoho webhooks (fired milliseconds apart for the same
# message) from racing past the read-status check before mark_as_read completes.
_processing_ids: set[str] = set()
_processing_lock = asyncio.Lock()


@router.post("/start")
async def start_service(request: Request):
    try:
        raw_body = await request.body()
        if not raw_body:
            logger.info("received_empty_body")
            return {"status": "success", "message": "Empty body"}

        try:
            payload = json.loads(raw_body.decode("utf-8"), parse_int=str)
        except json.JSONDecodeError:
            form_data = await request.form()
            payload = dict(form_data)

        subject        = payload.get("subject", "No Subject")
        sender         = payload.get("fromAddress", "Unknown")
        sender_name    = payload.get("fromName", "").strip()
        has_attachment = payload.get("hasAttachment", "No")

        message_id = (
            payload.get("messageIdString") or str(payload.get("messageId", ""))
        ).strip().rstrip(",").strip('"')

        folder_id = str(payload.get("folderId", "")).strip().rstrip(",").strip('"')

        logger.info(
            "webhook_received",
            sender=sender,
            subject=subject,
            has_attachment=has_attachment,
        )
        logger.debug("webhook_ids", message_id=message_id, folder_id=folder_id)

        if not message_id:
            logger.warning("missing_message_id")
            return {"status": "success", "message": "No message_id"}

        if not folder_id:
            logger.warning("missing_folder_id", message_id=message_id)
            return {"status": "success", "message": "No folder_id"}

        # ── Deduplication check (in-memory, instant) ───────────────────── #
        # Grab the lock briefly just to check+add atomically, then release.
        # The actual processing runs outside the lock so other messages
        # aren't blocked while this one is being handled.
        async with _processing_lock:
            if message_id in _processing_ids:
                logger.info(
                    "duplicate_webhook_blocked_in_memory",
                    message_id=message_id,
                )
                return {"status": "success", "message": "Duplicate webhook — ignored"}
            _processing_ids.add(message_id)

        try:
            # Authenticate once
            access_token = await zoho_client.get_access_token()
            account_id   = await zoho_client.get_account_id()

            # Validate message ID + read-status via Zoho API
            meta = await zoho_client.get_message_meta(
                account_id, folder_id, message_id, access_token
            )

            if meta is None:
                logger.warning("invalid_message_id", message_id=message_id)
                return {"status": "success", "message": "Invalid message ID — ignored"}

            status = str(meta.get("status", "0"))
            if status == "1":
                logger.info("duplicate_webhook_skipped", message_id=message_id)
                return {"status": "success", "message": "Already processed"}

            logger.info("processing_unread_message", message_id=message_id)

            # Mark as read IMMEDIATELY
            marked = await zoho_client.mark_as_read(account_id, message_id, access_token)
            if not marked:
                logger.warning("mark_as_read_failed", message_id=message_id)

            # Fetch email body
            body = await zoho_client.get_message_body(
                account_id, message_id, access_token, folder_id=folder_id
            )

            # Fetch and parse attachments (if any)
            attachments = []

            if has_attachment == "Yes":
                logger.info("fetching_attachments", message_id=message_id)
                raw_attachments = await zoho_client.get_attachments_as_bytes(
                    account_id, folder_id, message_id, access_token
                )

                for att in raw_attachments:
                    name         = att["name"]
                    file_bytes   = att["bytes"]
                    content_type = att["content_type"]

                    logger.info(
                        "processing_attachment",
                        filename=name,
                        size_bytes=len(file_bytes),
                        content_type=content_type,
                    )

                    parsed = attachment_parser.extract_attachment_text(name, file_bytes)
                    attachments.append(
                        {
                            "filename": name,
                            "text":     parsed["text"],
                            "urls":     parsed["urls"],
                            "payload":  file_bytes,
                        }
                    )

            # Delegate all business logic to EmailService
            await email_service.process_email(
                {
                    "subject":      subject,
                    "body":         body,
                    "sender_email": sender.lower().strip(),
                    "sender_name":  sender_name,
                    "attachments":  attachments,
                    "message_id":   message_id,
                    "folder_id":    folder_id,
                    "account_id":   account_id,
                    "access_token": access_token,
                    "zoho_client":  zoho_client,
                }
            )

            return {"status": "success", "message": "Email processed"}

        except Exception as e:
            async with _processing_lock:
                _processing_ids.discard(message_id)
            raise e

    except Exception as e:
        logger.exception("webhook_processing_error", error=str(e))
        return {"status": "error", "message": str(e)}
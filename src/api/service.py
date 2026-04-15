import json
import logging

from fastapi import APIRouter, Request

from src.core.config.settings import get_settings
from src.services.attachment_parser import AttachmentParserService
from src.services.email_services import EmailService
from src.services.zoho_services import ZohoClient

logger = logging.getLogger(__name__)
router = APIRouter()
settings = get_settings()

zoho_client = ZohoClient()
email_service = EmailService()
attachment_parser = AttachmentParserService()


@router.post("/start")
async def start_service(request: Request):
    """
    Zoho webhook endpoint.

    Strict deduplication + validation flow:

        1.  Parse webhook payload
        2.  Authenticate with Zoho (once, tokens reused)
        3.  Validate message ID — if Zoho says it's invalid, stop immediately
        4.  Check read status  → if already read, stop immediately
        5.  Mark as read RIGHT AWAY (before processing)
        6.  Fetch email body
        7.  Fetch & parse attachments (if any)
        8.  Delegate all business logic to EmailService
    """
    try:
        raw_body = await request.body()
        if not raw_body:
            logger.info("Received empty request body — ignoring")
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
            "Webhook received | From: %s | Subject: %s | Attachment: %s",
            sender, subject, has_attachment,
        )
        logger.debug("message_id=%s  folder_id=%s", message_id, folder_id)

        if not message_id:
            logger.warning("Webhook payload has no message_id — ignoring")
            return {"status": "success", "message": "No message_id"}

        if not folder_id:
            logger.warning("Webhook payload has no folder_id for message %s — ignoring", message_id)
            return {"status": "success", "message": "No folder_id"}

        # ── 2. Authenticate once ───────────────────────────────────────── #
        access_token = await zoho_client.get_access_token()
        account_id   = await zoho_client.get_account_id()

        # ── 3. Validate message ID ─────────────────────────────────────── #
        #    Zoho occasionally fires webhooks with stale/invalid message IDs
        #    (e.g. from moved emails or ghost triggers). We check metadata
        #    first and abort immediately if the message doesn't exist.
        meta = await zoho_client.get_message_meta(
            account_id, folder_id, message_id, access_token
        )

        if meta is None:
            # get_message_meta returns None only when Zoho explicitly says
            # the message ID is invalid (400 + "messageId is invalid")
            logger.warning(
                "Message %s does not exist in Zoho (invalid ID from webhook) — ignoring",
                message_id,
            )
            return {"status": "success", "message": "Invalid message ID — ignored"}

        # ── 4. Check read status ───────────────────────────────────────── #
        #    status "1" = already read → this is a duplicate webhook, skip it
        status = str(meta.get("status", "0"))
        if status == "1":
            logger.info(
                "Message %s is already marked as read — skipping (duplicate webhook)",
                message_id,
            )
            return {"status": "success", "message": "Already processed"}

        logger.info("Message %s is UNREAD — proceeding with processing", message_id)

        # ── 5. Mark as read IMMEDIATELY ────────────────────────────────── #
        #    Mark before processing so a mid-crash never causes reprocessing
        marked = await zoho_client.mark_as_read(account_id, message_id, access_token)
        if not marked:
            logger.warning(
                "Could not mark message %s as read — continuing but duplicates "
                "are possible if webhook fires again",
                message_id,
            )

        # ── 6. Fetch email body ────────────────────────────────────────── #
        body = await zoho_client.get_message_body(
            account_id, message_id, access_token, folder_id=folder_id
        )

        # ── 7. Fetch and parse attachments (if any) ───────────────────── #
        attachments = []

        if has_attachment == "Yes":
            logger.info("Fetching attachments from Zoho")
            raw_attachments = await zoho_client.get_attachments_as_bytes(
                account_id, folder_id, message_id, access_token
            )

            for att in raw_attachments:
                name         = att["name"]
                file_bytes   = att["bytes"]
                content_type = att["content_type"]

                logger.info(
                    "Processing attachment: %s | %d bytes | %s",
                    name, len(file_bytes), content_type,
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

        # ── 8. Delegate all business logic to EmailService ────────────── #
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
        logger.exception("Error processing webhook: %s", str(e))
        return {"status": "error", "message": str(e)}
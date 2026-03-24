from fastapi import APIRouter, Request
from src.workers.email_worker import EmailWorkerManager
from src.core.config.settings import get_settings
import json
import logging
logger = logging.getLogger(__name__)
router = APIRouter()
worker_manager = EmailWorkerManager()
settings = get_settings()



from src.services.zoho_services import ZohoClient
zoho_client = ZohoClient()


from src.services.attachment_parser import process_pdf_bytes

@router.post("/start")
async def start_service(request: Request):
    try:
        raw_body = await request.body()

        if not raw_body:
            logger.info("Received empty request body")
            return {"status": "success", "message": "Empty body"}

        raw_str = raw_body.decode("utf-8")

        try:
            payload = json.loads(raw_str, parse_int=str)
        except json.JSONDecodeError:
            form_data = await request.form()
            payload = dict(form_data)

        subject        = payload.get("subject", "No Subject")
        sender         = payload.get("fromAddress", "Unknown")
        to_address     = payload.get("toAddress", "")
        has_attachment = payload.get("hasAttachment", "No")

        message_id = (
            payload.get("messageIdString")
            or str(payload.get("messageId", ""))
        )
        message_id = message_id.strip().rstrip(",").strip('"')
        folder_id  = str(payload.get("folderId", "")).strip().rstrip(",").strip('"')

        logger.info("New Email Received")
        logger.info(f"From       : {sender}")
        logger.info(f"To         : {to_address}")
        logger.info(f"Subject    : {subject}")
        logger.debug(f"Message ID : {message_id}")
        logger.debug(f"Folder ID  : {folder_id}")
        logger.info(f"Attachment : {has_attachment}")

        extracted_text = ""

        if has_attachment == "Yes" and message_id and folder_id:
            logger.info("Fetching attachments from Zoho")

            access_token = await zoho_client.get_access_token()
            account_id   = await zoho_client.get_account_id()

            attachments = await zoho_client.get_attachments_as_bytes(
                account_id, folder_id, message_id, access_token
            )

            logger.info(f"Found {len(attachments)} attachment(s)")

            for attachment in attachments:
                name         = attachment["name"]
                file_bytes   = attachment["bytes"]
                content_type = attachment["content_type"]
                size         = attachment["size"]

                logger.info(f"{name} | {size} bytes | {content_type}")

                if "pdf" in content_type.lower() or name.endswith(".pdf"):
                    extracted_text = process_pdf_bytes(name, file_bytes)
                    logger.info(f"PDF processed: {len(extracted_text)} chars extracted")

                elif "image" in content_type.lower():
                    logger.debug(f"Image bytes ready: {len(file_bytes)} bytes")

                elif "word" in content_type.lower() or name.endswith(".docx"):
                    logger.debug(f"Word doc bytes ready: {len(file_bytes)} bytes")

                else:
                    logger.debug(f"Other file: {len(file_bytes)} bytes")

        if not worker_manager.is_running():
            logger.info("Starting email worker...")
            await worker_manager.start(interval=30)
        else:
            logger.debug("Worker already running")

        return {
            "status": "success",
            "message": "Email processed",
            "extracted_chars": len(extracted_text),
        }

    except Exception as e:
        logger.exception(f"Error processing email: {str(e)}")
        return {"status": "error", "message": str(e)}
import imaplib
import email
from email.message import EmailMessage
from email.header import decode_header
from email.utils import parseaddr
from typing import List, Dict, Tuple
import logging

from .attachment_parser import extract_attachment_text
from src.llm.classifier import classify_email
from src.db.database import create_table, insert_or_update_applicant
from src.templates.templates import TEMPLATES
from src.services.email_sender import send_email

logger = logging.getLogger(__name__)

email_template_no_contact = TEMPLATES.get("no_contact_number")
email_template_no_attachment = TEMPLATES.get("no_attachment")


class EmailService:
    INBOX = "INBOX"
    SPAM = "Spam"            
    OTHER_FOLDER = "OTHER_EMAILS"

    def __init__(self, server: str, username: str, password: str):
        self.server = server
        self.username = username
        self.password = password
        self.conn = None

    # IMAP CONNECTION

    def connect(self) -> bool:
        try:
            self.conn = imaplib.IMAP4_SSL(self.server, timeout=30)
            self.conn.login(self.username, self.password)
            logger.info("Connected to IMAP server")
            return True
        except Exception as e:
            logger.exception("IMAP connection failed")
            self.conn = None
            return False

    def logout(self):
        if self.conn:
            try:
                self.conn.logout()
            except Exception:
                pass
            self.conn = None

    # UTILITIES
    @staticmethod
    def _decode(value):
        if not value:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="ignore")
        return value

    # FOLDER MANAGEMENT 
    def ensure_folder_exists(self, folder_name: str):
        status, folders = self.conn.list()
        if status != "OK":
            return

        for f in folders:
            if folder_name.encode() in f:
                return

        logger.info(f"Creating folder: {folder_name}")
        self.conn.create(folder_name)

    def move_email(self, eid: bytes, folder_name: str):
        self.ensure_folder_exists(folder_name)
        self.conn.copy(eid, folder_name)
        self.conn.store(eid, "+FLAGS", "\\Deleted")
        self.conn.expunge()

    # EMAIL CONTENT 

    def get_text(self, msg: EmailMessage) -> Tuple[str, List[Dict]]:
        body = ""
        attachments = []

        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                disp = str(part.get("Content-Disposition", ""))

                if ctype == "text/plain" and "attachment" not in disp:
                    payload = part.get_payload(decode=True)
                    if payload:
                        body += payload.decode("utf-8", errors="ignore")

                if "attachment" in disp:
                    filename = part.get_filename()
                    payload = part.get_payload(decode=True)
                    if filename and payload:
                        text = extract_attachment_text(filename, payload)
                        attachments.append({
                            "filename": filename,
                            "text": text
                        })
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                body = payload.decode("utf-8", errors="ignore")

        return body.strip(), attachments

    # EMAIL PROCESSING #

    def process_email(self, email_data: Dict, eid: bytes):
        subject = email_data["subject"]
        body = email_data["body"]
        attachments = email_data["attachments"]
        sender_email = email_data["sender_email"]
        sender_name = email_data["sender_name"]
        source_folder = email_data["source_folder"]

        create_table()

        # ---------- NO ATTACHMENT ---------- #
        if not attachments:
            result = classify_email(subject=subject, body=body)

            first_name = (
                result.user_name.split()[0]
                if result and result.user_name
                else sender_name or "Candidate"
            )

            if result.phone_number is None:
                email_body = email_template_no_attachment["body"].format(
                    first_name=first_name
                )
                send_email(
                    sender_email,
                    email_body,
                    email_template_no_attachment["subject"],
                    image_path="Palm Mind Logo.jpg"
                )
                logger.info(f"No-attachment email sent to {sender_email}")
            return

        # WITH ATTACHMENTS
        for attachment in attachments:
            combined_text = f"""
            Email Body:
            {body}

            Resume Content:
            {attachment['text']}
            """

            result = classify_email(subject=subject, body=combined_text)

            if result and result.role == "OTHER":
                logger.info("Classified as OTHER → moving email")
                self.move_email(eid, self.OTHER_FOLDER)
                return

            first_name = (
                result.user_name.split()[0]
                if result and result.user_name
                else "Candidate"
            )

            if result.phone_number is None:
                email_body = email_template_no_contact["body"].format(
                    first_name=first_name
                )
                send_email(
                    result.email or sender_email,
                    email_body,
                    email_template_no_contact["subject"],
                    image_path="Palm Mind Logo.jpg"
                )
                logger.info("No-contact email sent")
                return

            insert_or_update_applicant(
                result.user_name,
                result.email.lower().strip(),
                result.phone_number
            )

        # Rescue good emails from Spam
        if source_folder == self.SPAM:
            self.move_email(eid, self.INBOX)


    def fetch_unseen_from_folder(self, folder: str):
        logger.info(f"Checking UNSEEN emails in {folder}")

        status, _ = self.conn.select(folder)
        if status != "OK":
            logger.warning(f"Cannot select folder: {folder}")
            return

        status, data = self.conn.search(None, "UNSEEN")
        if status != "OK" or not data or not data[0]:
            return

        for eid in data[0].split():
            try:
                status, msg_data = self.conn.fetch(eid, "(RFC822)")
                if status != "OK":
                    continue

                msg = email.message_from_bytes(msg_data[0][1])

                sender_name, sender_email = parseaddr(msg.get("From", ""))
                sender_email = sender_email.lower().strip()

                subject_raw, _ = decode_header(msg.get("Subject") or "")[0]
                subject = self._decode(subject_raw)

                body, attachments = self.get_text(msg)

                email_data = {
                    "subject": subject,
                    "body": body,
                    "attachments": attachments,
                    "sender_name": sender_name.strip(),
                    "sender_email": sender_email,
                    "source_folder": folder,
                }

                self.process_email(email_data, eid)
                self.conn.store(eid, "+FLAGS", "\\Seen")

            except Exception:
                logger.exception(f"Failed processing email {eid}")

    def fetch_unseen(self):
        if not self.conn and not self.connect():
            return

        self.fetch_unseen_from_folder(self.INBOX)
        self.fetch_unseen_from_folder(self.SPAM)

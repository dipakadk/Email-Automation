import imaplib
import email
from email.message import EmailMessage
from email.header import decode_header
from email.utils import parsedate_to_datetime
from typing import List, Dict, Tuple
import logging

from .attachment_parser import extract_attachment_text
from src.llm.classifier import classify_email
from src.db.database import create_table, insert_or_update_applicant

logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self, server: str, username: str, password: str, mailbox: str = "INBOX"):
        self.server = server
        self.username = username
        self.password = password
        self.mailbox = mailbox
        self.conn = None

    def connect(self) -> bool:
        try:
            self.conn = imaplib.IMAP4_SSL(self.server, timeout=30)
            self.conn.login(self.username, self.password)
            self.conn.select(self.mailbox)
            logger.info(f"Connected to {self.username}")
            return True
        except Exception as e:
            logger.exception(f"IMAP connection failed for {self.username}: {e}")
            self.conn = None
            return False

    def logout(self):
        if self.conn:
            try:
                self.conn.close()
                self.conn.logout()
            except Exception:
                pass
            self.conn = None

    @staticmethod
    def _decode(value):
        if not value:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="ignore")
        return value

    def get_text(self, msg: EmailMessage) -> Tuple[str, List[Dict]]:
        """
        Extract email body and attachments
        """
        body = ""
        attachments = []

        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                disp = str(part.get("Content-Disposition"))

                # Plain text body
                if ctype == "text/plain" and "attachment" not in disp:
                    payload = part.get_payload(decode=True)
                    if payload:
                        body += payload.decode("utf-8", errors="ignore")

                # Attachments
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

    def process_email(self, email_data: Dict):
        """
        Process one email:
        - classify email
        - extract applicant info
        - insert or update database
        """
        subject = email_data["subject"]
        body = email_data["body"]
        attachments = email_data["attachments"]

        create_table()

        # Case 1: No attachments
        if not attachments:
            result = classify_email(subject=subject, body=body)
            if result and result.role != "OTHER":
                insert_or_update_applicant(
                    result.user_name,
                    result.email.lower().strip(),
                    result.phone_number
                )
            return

        # Case 2: With attachments (multiple resumes)
        for attachment in attachments:
            combined_text = f"""
            Email Body:
            {body}

            Resume Content:
            {attachment['text']}
            """

            result = classify_email(subject=subject, body=combined_text)
            print("The result is==========================================================")
            print(result)
            if result and result.role != "OTHER":
                insert_or_update_applicant(
                    result.user_name,
                    result.email.lower().strip(),
                    result.phone_number
                )

    def fetch_unseen(self):
        """
        Fetch and process UNSEEN emails only
        """
        if not self.conn and not self.connect():
            return

        self.conn.select(self.mailbox)
        status, data = self.conn.search(None, "UNSEEN")

        if status != "OK" or not data or not data[0]:
            logger.info("No unseen emails found")
            return

        for eid in data[0].split():
            try:
                status, msg_data = self.conn.fetch(eid, "(RFC822)")
                if status != "OK":
                    continue

                raw_msg = msg_data[0][1]
                msg = email.message_from_bytes(raw_msg)

                subject_raw, _ = decode_header(msg.get("Subject") or "")[0]
                subject = self._decode(subject_raw)

                body, attachments = self.get_text(msg)

                email_data = {
                    "subject": subject,
                    "body": body,
                    "attachments": attachments,
                }

                self.process_email(email_data)

                # Mark email as seen
                self.conn.store(eid, "+FLAGS", "\\Seen")

            except Exception as e:
                logger.exception(f"Failed processing email {eid}: {e}")

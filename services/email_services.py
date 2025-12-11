import imaplib
import email
from email.message import EmailMessage
from email.header import decode_header
from email.utils import parsedate_to_datetime
from typing import List, Dict
import logging
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class EmailService:
    def __init__(self, server: str, username: str, password: str, mailbox: str = "INBOX"):
        self.server = server
        self.username = username
        self.password = password
        self.mailbox = mailbox
        self.conn = None

    def connect(self):
        """Connect to IMAP server"""
        try:
            self.conn = imaplib.IMAP4_SSL(self.server)
            self.conn.login(self.username, self.password)
            self.conn.select(self.mailbox)
            logger.info("Connected to IMAP server and selected mailbox '%s'", self.mailbox)
        except Exception as e:
            logger.exception("Failed to connect to IMAP server: %s", e)
            self.conn = None

    def logout(self):
        """Logout and close connection"""
        if self.conn:
            try:
                self.conn.close()
            except Exception:
                pass
            try:
                self.conn.logout()
            except Exception:
                pass
            self.conn = None
            logger.info("Logged out from IMAP server")

    @staticmethod
    def _decode_value(value):
        if not value:
            return ""
        if isinstance(value, bytes):
            try:
                return value.decode()
            except Exception:
                return value.decode("utf-8", errors="ignore")
        return value

    def get_text(self, msg: EmailMessage) -> str:
        """Extract plain text from email"""
        body = ""
        try:
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    disp = str(part.get("Content-Disposition"))
                    if ctype == "text/plain" and "attachment" not in disp:
                        payload = part.get_payload(decode=True)
                        if payload:
                            body += payload.decode("utf-8", errors="ignore")
            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    body = payload.decode("utf-8", errors="ignore")
        except Exception as e:
            logger.exception("Failed parsing email body: %s", e)
        return body.strip()

    def fetch_unseen(self) -> List[Dict]:
        """Fetch all unseen (unread) emails."""
        # Reconnect if connection is lost
        if not self.conn:
            self.connect()
        if not self.conn:
            return []

        try:
            # Refresh mailbox to get latest emails
            self.conn.select(self.mailbox)

            status, data = self.conn.search(None, 'UNSEEN')
            if status != 'OK' or not data or not data[0]:
                return []

            email_ids = data[0].split()
            results = []

            for eid in reversed(email_ids):
                try:
                    _, msg_data = self.conn.fetch(eid, '(RFC822)')
                    if not msg_data or not msg_data[0]:
                        continue

                    raw_msg = msg_data[0][1]
                    msg = email.message_from_bytes(raw_msg)

                    subject_raw, enc = decode_header(msg.get('Subject') or '')[0]
                    subject = self._decode_value(subject_raw)
                    sender = self._decode_value(msg.get('From'))
                    date_raw = msg.get('Date')
                    parsed_date = parsedate_to_datetime(date_raw) if date_raw else None
                    body = self.get_text(msg)

                    results.append({
                        "email_id": eid.decode() if isinstance(eid, bytes) else str(eid),
                        "from": sender,
                        "subject": subject,
                        "date": parsed_date,
                        "body": body,
                    })

                    # Mark as seen
                    self.conn.store(eid, "+FLAGS", "\\Seen")

                except Exception:
                    logger.exception("Error reading email %s", eid)

            return results

        except imaplib.IMAP4.error:
            logger.warning("IMAP error, reconnecting...")
            self.logout()
            self.connect()
            return []

        except Exception as e:
            logger.exception("Error fetching unseen emails: %s", e)
            return []

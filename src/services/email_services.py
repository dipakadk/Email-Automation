import imaplib
import email
from email.message import EmailMessage
from email.header import decode_header
from email.utils import parsedate_to_datetime
from typing import List, Dict
import logging
import time
from .attachment_parser import extract_attachment_text
from src.Templates.templates import TEMPLATES
from src.llm.classifier import classify_email
from .email_sender import send_email
# from src.repositories.applicant_repo import save_applicant
# from src.repositories.applicant_repo import get_applicant_by_email

import streamlit as st
import pandas as pd
st.title("Applicants")


from src.db.database import create_table,insert_or_update_applicant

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
        """Extract plain text + attachment text from email"""
        body = ""
        attachments_text = "" 

        try:
            if msg.is_multipart():
                for part in msg.walk():
                    ctype = part.get_content_type()
                    disp = str(part.get("Content-Disposition"))

                    # Plain text body (not attachment)
                    if ctype == "text/plain" and "attachment" not in disp:
                        payload = part.get_payload(decode=True)
                        if payload:
                            body += payload.decode("utf-8", errors="ignore")

                    if "attachment" in disp:
                        filename = part.get_filename()
                        if filename:
                            payload = part.get_payload(decode=True)
                            if payload:
                                attachments_text += extract_attachment_text(filename, payload)

            else:
                payload = msg.get_payload(decode=True)
                if payload:
                    body = payload.decode("utf-8", errors="ignore")

        except Exception as e:
            logger.exception("Failed parsing email body: %s", e)

        return (body + "\n\n" + attachments_text).strip()


    def fetch_unseen(self) -> List[Dict]:
        """Fetch all unseen (unread) emails."""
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
            print("The result is-----======")
            print(results)
            email_content = results[0]
            print("FROM=======",email_content['from'])
            subject = email_content['subject']
            body = email_content['body']
            subject = str(subject)
            classification_result = classify_email(subject=subject,body=body)
            print("Classification result is=======")
            print(classification_result)
            applicant_name_from_cv = classification_result.user_name
            logger.info("The applicant name from cv is: %s", applicant_name_from_cv)
            applicant_email_from_cv = classification_result.email
            logger.info("The applicant email address from cv is: %s", applicant_email_from_cv)
            applicant_contact_from_cv = classification_result.phone_number
            logger.info("The applicant phone number from cv is: %s",applicant_contact_from_cv)

            # Ensure table exists
            create_table()

            # Store applicant info in database
            insert_or_update_applicant(applicant_name_from_cv, applicant_email_from_cv, applicant_contact_from_cv)
            
            
            
            
            # applicants = fetch_all_applicants()
            # for a in applicants:
            #     print(f"ID: {a[0]}, Name: {a[1]}, Email: {a[2]}, Phone: {a[3]}")

            # save_applicant(
            #     applicant_name_from_cv,
            #     applicant_email_from_cv,
            #     applicant_contact_from_cv
            # )

            # applicant = get_applicant_by_email(applicant_email_from_cv)

            # if applicant:
            #     print("=========================================================")
                
            #     logger.info(
            #         "Applicant already exists: %s | %s | %s",
            #         applicant.name,
            #         applicant.email,
            #         applicant.phone
            #     )


            if applicant_contact_from_cv:
                email_templates = TEMPLATES.get("ML/AI Engineer Intern")
                body = email_templates['body'].format(
                    applicant_name_from_cv = applicant_name_from_cv
                )
                # send_email(applicant_email_from_cv,body,email_templates["subject"])
                logger.info(f"Email sent successfully to {applicant_email_from_cv}")
                
            return results

        except imaplib.IMAP4.error:
            logger.warning("IMAP error, reconnecting...")
            self.logout()
            self.connect()
            return []

        except Exception as e:
            logger.exception("Error fetching unseen emails: %s", e)
            return []

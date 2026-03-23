import email
import imaplib
import logging
from datetime import datetime, timezone
from email.header import decode_header
from email.message import EmailMessage
from email.utils import parseaddr
from typing import Dict, List, Tuple

from src.core.config.settings import get_settings
from src.db.database import create_table, insert_or_update_applicant
from src.llm.check_task import check_task_email
from src.llm.classifier import classify_email
from src.services.attachment_parser import extract_attachment_text
from src.services.email_sender import send_email
from src.templates.templates import TEMPLATES
from src.utils.github import classify_github_link
from src.db.database import store_cv_file



logger = logging.getLogger(__name__)
settings = get_settings()

email_template_no_contact = TEMPLATES["no_contact_number"]
email_template_no_attachment = TEMPLATES["no_attachment"]
email_ml_junior = TEMPLATES["junior_ml_engineer"]

LOGO_PATH = "src/static/images/Palm Mind Logo.jpg"


class EmailService:
    INBOX = "INBOX"
    SPAM = "Spam"
    OTHER_FOLDER = "OTHER_EMAILS"

    def __init__(self, server: str, username: str, password: str):
        self.server = server
        self.username = username
        self.password = password
        self.conn = None

    #IMAP 
    def connect(self) -> bool:
        try:
            self.conn = imaplib.IMAP4_SSL(self.server, timeout=30)
            self.conn.login(self.username, self.password)
            logger.info("Connected to IMAP: %s (%s)", self.server, self.username)
            return True
        except Exception:
            logger.exception("IMAP connection failed: %s", self.server)
            self.conn = None
            return False

    def logout(self) -> None:
        if self.conn:
            try:
                self.conn.logout()
            except Exception:
                pass
            self.conn = None

    # Utilities
    @staticmethod
    def _decode(value) -> str:
        if not value:
            return ""
        if isinstance(value, bytes):
            return value.decode("utf-8", errors="ignore")
        return value

    # Folder management
    def ensure_folder_exists(self, folder_name: str) -> None:
        status, folders = self.conn.list()
        if status != "OK":
            return
        # Create folder only if it doesn't already exist
        if not any(folder_name.encode() in f for f in folders):
            logger.info("Creating IMAP folder: %s", folder_name)
            self.conn.create(folder_name)

    def move_email(self, eid: bytes, folder_name: str) -> None:
        self.ensure_folder_exists(folder_name)
        self.conn.copy(eid, folder_name)
        self.conn.store(eid, "+FLAGS", "\\Deleted")
        self.conn.expunge()

    # Body + attachment extraction
    def get_text(self, msg: EmailMessage) -> Tuple[str, List[Dict]]:
        body = ""
        attachments = []

        if msg.is_multipart():
            for part in msg.walk():
                ctype = part.get_content_type()
                disp = str(part.get("Content-Disposition", ""))

                # Collect plain-text body parts
                if ctype == "text/plain" and "attachment" not in disp:
                    payload = part.get_payload(decode=True)
                    if payload:
                        body += payload.decode("utf-8", errors="ignore")

                # Parse file attachments (PDF / DOCX)
                if "attachment" in disp:
                    filename = part.get_filename()
                    payload = part.get_payload(decode=True)
                    if filename and payload:
                        parsed = extract_attachment_text(filename, payload)
                        attachments.append({
                            "filename": filename,
                            "text": parsed["text"],
                            "urls": parsed["urls"],
                            "payload": payload
                        })
        else:
            payload = msg.get_payload(decode=True)
            if payload:
                body = payload.decode("utf-8", errors="ignore")

        return body.strip(), attachments

    # Core processing logic

    async def process_email(self, email_data: Dict, eid: bytes) -> None:
        print("The email data is =============================================================",email_data)
        print("//////////////////////////////////////////////////////////////////////////////////////")
        subject = email_data["subject"]
        body = email_data["body"]
        attachments = email_data["attachments"]
        sender_email = email_data["sender_email"]
        sender_name = email_data["sender_name"]

        create_table()

        # No attachment path
        if not attachments:
            check_github = check_task_email(subject, body)
            github_task_url = str(check_github.github_task_url)
            repo_type = classify_github_link(github_task_url)
            result = await classify_email(subject, body)

            # Resolve display name and email to use
            full_name = (result.user_name.strip() if result and result.user_name
                         else sender_name.strip() or "Candidate")
            first_name = full_name.split()[0]
            email_to_use = (result.email.lower().strip() if result and result.email
                            else sender_email.lower().strip())

            # No GitHub link found
            if github_task_url == "None":
                if result and result.role == "OTHER":
                    # Non-application email — archive and keep unread
                    self.conn.store(eid, "-FLAGS", "\\Seen")
                    self.move_email(eid, self.OTHER_FOLDER)
                    return

                if result and result.role != "OTHER":
                    # Application email but no CV — ask for attachment
                    send_email(
                        email_to_use,
                        email_template_no_attachment["body"].format(first_name=first_name),
                        email_template_no_attachment["subject"],
                        image_path=LOGO_PATH,
                    )
                    return

            # GitHub link found
            if github_task_url and github_task_url != "None":
                if repo_type == "repo":
                    # Save task repo to existing applicant record
                    existing = settings  # replace with real DB lookup if needed
                    insert_or_update_applicant(
                        name=full_name,
                        email=sender_email,
                        task_repo=github_task_url,
                    )
                    # TODO: send task-received confirmation email
                    return
                else:
                    # Link is not a repo (profile, gist, etc.) — archive it
                    self.move_email(eid, self.OTHER_FOLDER)
                    self.conn.store(eid, "-FLAGS", "\\Seen")
                    return

        
        
        
        # With attachment path

        for attachment in attachments:
            combined_text = f"{body}\n{attachment['text']}\n{attachment['urls']}"
            result = await classify_email(subject, combined_text)
            logger.info("CV classification result: %s", result)

            if result.role == "OTHER":
                self.move_email(eid, self.OTHER_FOLDER)
                self.conn.store(eid, "-FLAGS", "\\Seen")
                return

            email_to_use = result.email.lower().strip() if result.email else sender_email
            full_name = (result.user_name.strip() if result.user_name
                        else sender_name.strip() or "Candidate")
            first_name = full_name.split()[0]

            if not result.phone_number:
                send_email(
                    email_to_use,
                    email_template_no_contact["body"].format(first_name=first_name),
                    email_template_no_contact["subject"],
                    image_path=LOGO_PATH,
                )
                return

            # attachment["payload"] is the raw bytes — see note below
            if attachment.get("payload"):
                store_cv_file(
                    email=email_to_use,
                    filename=attachment["filename"],
                    file_bytes=attachment["payload"],
                )

            insert_or_update_applicant(
                name=full_name,
                email=email_to_use,
                phone=result.phone_number,
                linkedin=result.linkedIn,
                user_github=result.user_github,
                experience=result.experience,
                skills=result.skills,
                project_topics=result.project_topics,
                education=result.education,
            )

            if result.role == "ML Junior":
                send_email(
                    email_to_use,
                    email_ml_junior["body"].format(first_name=first_name),
                    email_ml_junior["subject"],
                    image_path=LOGO_PATH,
                )
    # ── Fetch loop ────────────────────────────────────────────────────────────

    async def fetch_unseen_from_folder(self, folder: str) -> None:
        status, _ = self.conn.select(folder)
        if status != "OK":
            return

        status, data = self.conn.search(None, "UNSEEN")
        if status != "OK" or not data[0]:
            return
        logger.info("Found %s unseen emails in folder: %s", len(data[0].split()), folder)

        for eid in data[0].split():
            try:
                status, msg_data = self.conn.fetch(eid, "(RFC822)")
                msg = email.message_from_bytes(msg_data[0][1])

                sender_name, sender_email = parseaddr(msg.get("From", ""))
                subject_raw, _ = decode_header(msg.get("Subject") or "")[0]
                body, attachments = self.get_text(msg)
                logger.info("Processing email from: %s <%s>, subject: %s", sender_name, sender_email, self._decode(subject_raw))

                await self.process_email(
                    {
                        "subject": self._decode(subject_raw),
                        "body": body,
                        "attachments": attachments,
                        "sender_name": sender_name.strip(),
                        "sender_email": sender_email.lower().strip(),
                        "source_folder": folder,
                    },
                    eid,
                )

                # Mark as read after successful processing
                self.conn.store(eid, "+FLAGS", "\\Seen")
                logger.info("Email processed and marked as read: %s", sender_email)

            except Exception:
                logger.exception("Failed to process email id=%s", eid)

    async def fetch_unseen(self) -> None:
        # Reconnect if connection dropped
        if not self.conn and not self.connect():
            return
        await self.fetch_unseen_from_folder(self.INBOX)
        await self.fetch_unseen_from_folder(self.SPAM)
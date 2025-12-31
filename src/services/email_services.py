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
from src.utils import extract_task_repos_from_text
from src.llm.check_task import check_task_email
from src.utils.github import classify_github_link
from src.db.database import get_db_connection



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
                        parsed = extract_attachment_text(filename, payload)
                        attachments.append({
                            "filename": filename,
                            "text": parsed['text'],
                            "urls": parsed["urls"]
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
        text_for_github = f"{subject}\n{body}"
        task_repos = extract_task_repos_from_text(text_for_github)
        print('The task repo is===========',task_repos)

        if task_repos:
            logger.info(f"Task GitHub repos found (outside resume): {task_repos}")

        create_table()


        #NO ATTACHMENT 
        if not attachments:
            result=check_task_email(subject=subject, body=body)

            github_task_url = result.github_task_url.__str__()
            check_repo_task = classify_github_link(github_task_url)

            first_name = (
                result.user_name.split()[0]
                if result and result.user_name
                else sender_name or "Candidate"
            )

            email_to_use = (
                result.email.lower().strip()
                if result and result.email
                else sender_email.lower().strip()
            )

            if result.phone_number is None and github_task_url=="None" or check_repo_task== "root":

                email_body = email_template_no_attachment["body"].format(
                    first_name=first_name
                )
                send_email(
                    email_to_use,
                    email_body,
                    email_template_no_attachment["subject"],
                    image_path="Palm Mind Logo.jpg"
                )
                logger.info(f"No-attachment email sent to {sender_email}")
           
           
            else:
                if check_repo_task == "repo":
                    phone_to_use = None
                    linkedin_to_use = None
                    github_to_use = None

                    with get_db_connection() as conn:
                        cur = conn.cursor()
                        # Fetch all relevant columns
                        cur.execute("SELECT phone, linkedin, user_github FROM applicants WHERE email = ?", (email_to_use,))
                        row = cur.fetchone()

                        if row:
                            phone_to_use = row["phone"] if row["phone"] else None
                            linkedin_to_use = row["linkedin"] if row["linkedin"] else None
                            github_to_use = row["user_github"] if row["user_github"] else None

                    insert_or_update_applicant(
                        name=first_name,
                        email=email_to_use,
                        phone=phone_to_use,
                        linkedin=linkedin_to_use,
                        user_github=github_to_use,
                        task_repo=github_task_url
                    )
                    logger.info("Update and stored in database successfully!")
                    return




        # WITH ATTACHMENTS
        for attachment in attachments:
            combined_text = f"""
            Email Body:
            {body}

            Resume Content:
            {attachment['text']}

            Urls:
            {attachment['urls']}

            """
            result = classify_email(subject=subject, body=combined_text)
            print("The result is======",result)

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
                result.phone_number,
                result.linkedIn,
                result.user_github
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

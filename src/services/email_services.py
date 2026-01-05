import imaplib
import email
from email.message import EmailMessage
from email.header import decode_header
from email.utils import parseaddr
from typing import List, Dict, Tuple
import logging
from src.utils import extract_task_repos_from_text

from .attachment_parser import extract_attachment_text
from src.llm.classifier import classify_email
from src.db.database import create_table, insert_or_update_applicant
from src.templates.templates import TEMPLATES
from src.services.email_sender import send_email
from src.llm.check_task import check_task_email
from src.utils.github import classify_github_link
from pymongo import MongoClient
import os

logger = logging.getLogger(__name__)

email_template_no_contact = TEMPLATES["no_contact_number"]
email_template_no_attachment = TEMPLATES["no_attachment"]
email_ml_junior = TEMPLATES["junior_ml_engineer"]

# MongoDB setup
client = MongoClient(os.getenv("MONGO_URI", "mongodb://localhost:27017"))
db = client[os.getenv("MONGO_DB_NAME", "palmmind")]
collection = db["applicants"]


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



    def process_email(self, email_data: Dict, eid: bytes):
        subject = email_data["subject"]
        body = email_data["body"]
        attachments = email_data["attachments"]
        sender_email = email_data["sender_email"]
        sender_name = email_data["sender_name"]
        source_folder = email_data["source_folder"]
        create_table()



        # NO ATTACHMENT
        if not attachments:
            print("No attachemt available=====")
            check_github = check_task_email(subject, body)
            github_task_url = str(check_github.github_task_url)
            repo_type = classify_github_link(github_task_url)
            result = classify_email(subject, body)

            # Full name for DB, first name for email templates
            full_name = result.user_name.strip() if result and result.user_name else sender_name.strip() or "Candidate"
            first_name = full_name.split()[0]
            email_to_use = result.email.lower().strip() if result and result.email else sender_email.lower().strip()

            if github_task_url == "None":
                if result and result.role == "OTHER":
                    logger.info("Classified as OTHER → moving email & keeping unread")
                    self.conn.store(eid, "-FLAGS", "\\Seen")
                    self.move_email(eid, self.OTHER_FOLDER)
                    return



                if result and result.role != "OTHER":
                    send_email(
                    email_to_use,
                    email_template_no_attachment["body"].format(first_name=first_name),
                    email_template_no_attachment["subject"],
                    image_path="Palm Mind Logo.jpg",
                    )
                    return


                
            if github_task_url:
                if repo_type == "repo":
                    existing = collection.find_one({"email": sender_email})
                    insert_or_update_applicant(
                    name=full_name,
                    email=sender_email,
                    phone=existing.get("phone") if existing else None,
                    linkedin=existing.get("linkedin") if existing else None,
                    user_github=existing.get("user_github") if existing else None,
                    task_repo=github_task_url,
                    )
                    # return

                    send_email(
                        #ccc
                    # sender_email,
                    # email_template_no_attachment["body"].format(first_name=first_name),
                    # email_template_no_attachment["subject"],
                    # image_path="Palm Mind Logo.jpg",
                    )
                    return
                
                else:
                    self.move_email(eid, self.OTHER_FOLDER)
                    self.imap.store(eid, "-FLAGS", "\\Seen")
                    return
               
                # else:
                #     send_email(
                #     sender_email,
                #     email_template_no_attachment["body"].format(first_name=first_name),
                #     email_template_no_attachment["subject"],
                #     image_path="Palm Mind Logo.jpg",
                #     )
                #     return



        # ================= WITH ATTACHMENT ================= #
        for attachment in attachments:
            combined_text = f"{body}\n{attachment['text']}\n{attachment['urls']}"
            result = classify_email(subject, combined_text)
            logger.info("The result from cv classification is =========%s",result)

            if result.role == "OTHER":
                self.move_email(eid, self.OTHER_FOLDER)
                self.imap.store(eid, "-FLAGS", "\\Seen")
                return

            email_to_use = result.email.lower().strip() if result.email else sender_email

            # Full name for DB, first name for email templates
            full_name = result.user_name.strip() if result.user_name else sender_name.strip() or "Candidate"
            first_name = full_name.split()[0]

            if not result.phone_number:
                send_email(
                    email_to_use,
                    email_template_no_contact["body"].format(first_name=first_name),
                    email_template_no_contact["subject"],
                    image_path="Palm Mind Logo.jpg",
                )
                return

            insert_or_update_applicant(
                name=full_name,
                email=email_to_use,
                phone=result.phone_number,
                linkedin=result.linkedIn,
                user_github=result.user_github,
                experience = result.experience,
                skills = result.skills,
                project_topics = result.project_topics,
                education = result.education

            )

            if result.role == "ML Junior":
                send_email(
                    email_to_use,
                    email_ml_junior["body"].format(first_name=first_name),
                    email_ml_junior["subject"],
                    image_path="Palm Mind Logo.jpg",
                )

   
   
   
    def fetch_unseen_from_folder(self, folder: str):
        status, _ = self.conn.select(folder)
        if status != "OK":
            return

        status, data = self.conn.search(None, "UNSEEN")
        if status != "OK" or not data[0]:
            return

        for eid in data[0].split():
            try:
                status, msg_data = self.conn.fetch(eid, "(RFC822)")
                msg = email.message_from_bytes(msg_data[0][1])

                sender_name, sender_email = parseaddr(msg.get("From", ""))
                subject_raw, _ = decode_header(msg.get("Subject") or "")[0]

                body, attachments = self.get_text(msg)

                self.process_email({
                    "subject": self._decode(subject_raw),
                    "body": body,
                    "attachments": attachments,
                    "sender_name": sender_name.strip(),
                    "sender_email": sender_email.lower().strip(),
                    "source_folder": folder,
                }, eid)

                self.conn.store(eid, "+FLAGS", "\\Seen")

            except Exception:
                logger.exception("Failed processing email %s", eid)

    def fetch_unseen(self):
        if not self.conn and not self.connect():
            return
        self.fetch_unseen_from_folder(self.INBOX)
        self.fetch_unseen_from_folder(self.SPAM)

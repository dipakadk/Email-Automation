import smtplib
import os
import uuid
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.utils import formataddr, make_msgid
from dotenv import load_dotenv

load_dotenv()

SMTP_HOST = os.getenv("SMTP_HOST")
SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
PASSWORD = os.getenv("PASSWORD")


def send_email(
    to_email: str,
    html_body: str,
    subject: str,
    image_path: str = None,
    in_reply_to: str = None,
    references: str = None,
):
    """
    Send an email with proper threading headers.
    """

    msg = MIMEMultipart("related")

    msg["From"] = formataddr(("Palm Mind Technology", EMAIL_ADDRESS))
    msg["To"] = to_email
    msg["Subject"] = subject

    # 🔑 Generate Message-ID
    message_id = make_msgid(domain="palmmind.com")
    msg["Message-ID"] = message_id

    # 🔁 Threading (CRITICAL)
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
    if references:
        msg["References"] = references

    msg.attach(MIMEText(html_body, "html"))

    # Attach image
    if image_path and os.path.exists(image_path):
        with open(image_path, "rb") as img:
            image = MIMEImage(img.read())
            image.add_header(
                "Content-Disposition",
                "attachment",
                filename=os.path.basename(image_path),
            )
            msg.attach(image)

    server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=30)
    server.ehlo()
    server.starttls()
    server.ehlo()
    server.login(EMAIL_ADDRESS, PASSWORD)
    server.send_message(msg)
    server.quit()

    return message_id  # 👈 store this if you want perfect threading












































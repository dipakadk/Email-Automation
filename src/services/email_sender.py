import os
import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.utils import formataddr, make_msgid

from src.core.config.settings import get_settings

settings = get_settings()


def send_email(
    to_email: str,
    html_body: str,
    subject: str,
    image_path: str = None,
    in_reply_to: str = None,
    references: str = None,
) -> str:
    """
    Send an HTML email with optional image attachment and threading headers.
    Returns the generated Message-ID for reply threading.
    """
    msg = MIMEMultipart("related")
    msg["From"] = formataddr(("Palm Mind Technology", settings.ZOHO_EMAIL))
    msg["To"] = to_email
    msg["Subject"] = subject

    # Unique message ID for threading
    message_id = make_msgid(domain="palmmind.com")
    msg["Message-ID"] = message_id

    # Threading headers — include when replying to an existing thread
    if in_reply_to:
        msg["In-Reply-To"] = in_reply_to
    if references:
        msg["References"] = references

    msg.attach(MIMEText(html_body, "html"))

    # Attach logo image if provided and file exists
    if image_path and os.path.exists(image_path):
        with open(image_path, "rb") as img:
            image = MIMEImage(img.read())
            image.add_header(
                "Content-Disposition",
                "attachment",
                filename=os.path.basename(image_path),
            )
            msg.attach(image)

    # Send via SMTP
    with smtplib.SMTP(settings.ZOHO_SMTP_HOST, settings.ZOHO_SMTP_PORT, timeout=30) as server:
        server.ehlo()
        server.starttls()
        server.ehlo()
        server.login(settings.ZOHO_EMAIL, settings.ZOHO_PASSWORD)
        server.send_message(msg)

    # Return message_id so caller can use it for reply threading
    return message_id
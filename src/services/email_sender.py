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
    msg["From"] = formataddr(("XYZ Organization", settings.GMAIL_EMAIL))
    msg["To"] = to_email
    msg["Subject"] = subject

    # Unique message ID for threading
    message_id = make_msgid(domain="xyzorganization.com")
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

    # Send via Gmail SMTP.
    # Port 465 uses implicit TLS; port 587 uses STARTTLS.
    gmail_email = settings.GMAIL_EMAIL.strip()
    gmail_password = "".join(settings.GMAIL_PASSWORD.split())

    if not gmail_email:
        raise ValueError("GMAIL_EMAIL is not configured")
    if not gmail_password:
        raise ValueError("GMAIL_PASSWORD is not configured. Set a Gmail app password.")

    try:
        if settings.GMAIL_SMTP_PORT == 465:
            with smtplib.SMTP_SSL(
                settings.GMAIL_SMTP_HOST,
                settings.GMAIL_SMTP_PORT,
                timeout=30,
            ) as server:
                server.login(gmail_email, gmail_password)
                server.send_message(msg)
        else:
            with smtplib.SMTP(
                settings.GMAIL_SMTP_HOST,
                settings.GMAIL_SMTP_PORT,
                timeout=30,
            ) as server:
                server.ehlo()
                server.starttls()
                server.ehlo()
                server.login(gmail_email, gmail_password)
                server.send_message(msg)
    except smtplib.SMTPAuthenticationError as error:
        raise RuntimeError(
            "Gmail SMTP authentication failed. Use a 16-character Gmail app password "
            "with 2-Step Verification enabled; do not use your normal Gmail password."
        ) from error
    except smtplib.SMTPServerDisconnected as error:
        raise RuntimeError(
            "Gmail closed the SMTP connection during authentication. Verify "
            "GMAIL_EMAIL, GMAIL_PASSWORD, 2-Step Verification, and that the app password is active."
        ) from error

    # Return message_id so caller can use it for reply threading
    return message_id
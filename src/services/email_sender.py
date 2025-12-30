import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.mime.image import MIMEImage
from email.utils import formataddr
from dotenv import load_dotenv
load_dotenv()
import os
smtp_host = os.getenv("SMTP_HOST")
smtp_port = int(os.getenv("SMTP_PORT", 587))
email_address = os.getenv("EMAIL_ADDRESS")
password = os.getenv("PASSWORD")


def send_email(to_email, html_body, subject, image_path=None):
    msg = MIMEMultipart()
    msg["From"] = formataddr(("Palm Mind Technology", os.getenv("EMAIL_ADDRESS")))
    msg["To"] = to_email
    msg["Subject"] = subject

    msg.attach(MIMEText(html_body, "html"))

    # Attach image
    if image_path and os.path.exists(image_path):
        with open(image_path, "rb") as img:
            image = MIMEImage(img.read())
            image.add_header(
                "Content-Disposition",
                "attachment",
                filename=os.path.basename(image_path)
            )
            msg.attach(image)

    server = smtplib.SMTP(smtp_host, smtp_port, timeout=30)
    server.ehlo()
    server.starttls()
    server.ehlo()
    server.login(email_address,password)
    server.send_message(msg)
    server.quit()

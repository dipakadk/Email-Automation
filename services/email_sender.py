import os
import email.message
import smtplib
from dotenv import load_dotenv
load_dotenv()

def send_email(to_email, message, title):
    smtp_server = os.getenv('SMTP_HOST')
    smtp_port = int(os.getenv('SMTP_PORT'))  
    sender_email = os.getenv('EMAIL_ADDRESS')
    password = os.getenv('PASSWORD')
    msg = email.message.EmailMessage()
    msg['From'] = sender_email
    msg['To'] = to_email
    msg['Subject'] = title
    msg.set_content(message, subtype='html') 
    smtp = smtplib.SMTP(smtp_server, smtp_port)
    smtp.starttls()
    smtp.login(sender_email, password)
    smtp.send_message(msg)
    smtp.quit()


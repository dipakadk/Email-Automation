import os
from dotenv import load_dotenv


load_dotenv()


class Settings:
    EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
    EMAIL_PASSWORD = os.getenv("EMAIL_PASSWORD")
    IMAP_SERVER = os.getenv("IMAP_SERVER", "imap.gmail.com")
    IMAP_PORT = int(os.getenv("IMAP_PORT", 993))
    IMAP_MAILBOX = os.getenv("IMAP_MAILBOX", "INBOX")


    SMTP_SERVER = os.getenv("SMTP_SERVER", "smtp.gmail.com")
    SMTP_PORT = int(os.getenv("SMTP_PORT", 587))
    SMTP_USERNAME = os.getenv("SMTP_USERNAME")
    SMTP_PASSWORD = os.getenv("SMTP_PASSWORD")


    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    OPENAI_MODEL = os.getenv("OPENAI_MODEL", "gpt-4o-mini")


    POLL_INTERVAL = int(os.getenv("POLL_INTERVAL_SECONDS", 60))


    FROM_NAME = os.getenv("FROM_NAME", "Hiring Team")
    FROM_EMAIL = os.getenv("FROM_EMAIL", EMAIL_ADDRESS)


settings = Settings()
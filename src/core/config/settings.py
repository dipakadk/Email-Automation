import os
from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser
load_dotenv()


class Settings:
    """Application settings and environment variables."""

    def __init__(self):

        
        self.EMAIL_MAP = {
            "deom_org": self._parse_emails(os.getenv("SEND_EMAIL_TO", ""))
        }
        # OpenAI / LLM
        self.OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY")
        self.llm = ChatOpenAI(
            openai_api_key=self.OPENAI_API_KEY,
            temperature=0,
            model="gpt-4o-mini"
        )

        self.IMAP_SERVER = os.getenv("IMAP_SERVER")
        self.EMAIL_ADDRESS = os.getenv("EMAIL_ADDRESS")
        self.PASSWORD = os.getenv("PASSWORD")
        self.SMTP_HOST = os.getenv("SMTP_HOST")
        self.SMTP_PORT = os.getenv("SMTP_PORT")


        self.str_output_parser = StrOutputParser()
        self.json_output_parser = JsonOutputParser()


    @staticmethod
    def _parse_emails(emails_str: str) -> list[str]:
        """Convert a comma-separated string to a list of emails."""
        return [email.strip() for email in emails_str.split(",") if email.strip()]


settings = Settings()

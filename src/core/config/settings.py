from functools import lru_cache
from typing import List

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings

load_dotenv()


@lru_cache(maxsize=None)
def _build_llm(
    api_key: str,
    model: str,
    temperature: float,
) -> ChatGoogleGenerativeAI:
    """One shared Gemini chat model per configuration."""
    return ChatGoogleGenerativeAI(
        model=model,
        google_api_key=api_key,
        temperature=temperature,
    )


# Settings
class Settings(BaseSettings):

    # App metadata
    APP_TITLE: str = "UEL Email Automation API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ALLOWED_ORIGINS: List[str] = ["*"]

    # MongoDB
    MONGO_URI: str = Field(default="mongodb://localhost:27018")
    MONGO_DB_NAME: str = Field(default="uel_email_automation")
    MONGO_COLLECTION_NAME: str = Field(default="job_applicants")

    # Gemini
    GEMINI_API_KEY: str = Field(default="")
    GEMINI_MODEL: str = Field(default="gemini-2.5-flash")
    GEMINI_TEMPERATURE: float = Field(default=0.0)

    # ZOHO IMAP
    ZOHO_IMAP_SERVER: str = Field(default="imap.zoho.com")
    ZOHO_EMAIL: str = Field(default="")
    ZOHO_PASSWORD: str = Field(default="")

    # ZOHO API
    ZOHO_CLIENT_ID: str = Field(default="")
    ZOHO_CLIENT_SECRET: str = Field(default="")
    ZOHO_REFRESH_TOKEN: str = Field(default="")

    # IMAP (incoming mail)
    GMAIL_IMAP_SERVER: str = Field(default="")
    GMAIL_EMAIL: str = Field(default="")
    GMAIL_PASSWORD: str = Field(default="")

    # SMTP (outgoing mail)
    SMTP_HOST: str = Field(default="")
    SMTP_PORT: int = Field(default=587)

    # Gmail SMTP
    GMAIL_SMTP_HOST: str = Field(default="smtp.gmail.com")
    GMAIL_SMTP_PORT: int = Field(default=587)

    # Zoho SMTP
    ZOHO_SMTP_HOST: str = "smtp.zoho.com"
    ZOHO_SMTP_PORT: int = 587

    # Recipients
    SEND_EMAIL_TO: str = Field(default="")

    # Worker
    DEFAULT_POLL_INTERVAL: int = 20

    # Gmail API (Pub/Sub + Gmail REST)
    GMAIL_CLIENT_ID: str = Field(default="")
    GMAIL_CLIENT_SECRET: str = Field(default="")
    GMAIL_REFRESH_TOKEN: str = Field(default="")
    GMAIL_PUBSUB_TOPIC: str = Field(default="")

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True
        extra = "ignore"

    # Validators
    @field_validator("SMTP_PORT", mode="before")
    @classmethod
    def parse_smtp_port(cls, v) -> int:
        return int(v)

    # Derived properties
    @property
    def email_recipients(self) -> list[str]:
        return [e.strip() for e in self.SEND_EMAIL_TO.split(",") if e.strip()]

    @property
    def email_map(self) -> dict[str, list[str]]:
        return {"demo_org": self.email_recipients}

    @property
    def llm(self) -> ChatGoogleGenerativeAI:
        if not self.GEMINI_API_KEY:
            raise ValueError("GEMINI_API_KEY is required. Add it to the .env file.")
        return _build_llm(
            self.GEMINI_API_KEY,
            self.GEMINI_MODEL,
            self.GEMINI_TEMPERATURE,
        )

    @property
    def str_output_parser(self) -> StrOutputParser:
        return StrOutputParser()

    @property
    def json_output_parser(self) -> JsonOutputParser:
        return JsonOutputParser()


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
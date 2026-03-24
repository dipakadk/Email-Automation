from functools import lru_cache
from typing import List

from dotenv import load_dotenv
from langchain_openai import ChatOpenAI
from langchain_core.output_parsers import StrOutputParser, JsonOutputParser
from pydantic import Field, MongoDsn, field_validator
from pydantic_settings import BaseSettings

load_dotenv()


# Settings
class Settings(BaseSettings):

    # App metadata
    APP_TITLE: str = "Palmmind Email Automation API"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = False
    ALLOWED_ORIGINS: List[str] = ["*"]

    # MongoDB
    MONGO_URI: str = Field(default="mongodb://localhost:27018")
    MONGO_DB_NAME: str = Field(default="palmmind")
    MONGO_COLLECTION_NAME: str = Field(default="job_applicants")

    # OpenAI
    OPENAI_API_KEY: str = Field(default="")
    OPENAI_MODEL: str = Field(default="gpt-4o-mini")

    # ZOHO IMAP
    ZOHO_IMAP_SERVER: str = Field(default="imap.zoho.com")
    ZOHO_EMAIL: str = Field(default="")
    ZOHO_PASSWORD: str = Field(default="")

    # ✅ ZOHO API (for webhook attachment downloads)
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

    # Recipients
    SEND_EMAIL_TO: str = Field(default="")

    # Worker
    DEFAULT_POLL_INTERVAL: int = 20

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = True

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
    def llm(self) -> ChatOpenAI:
        return ChatOpenAI(
            openai_api_key=self.OPENAI_API_KEY,
            model=self.OPENAI_MODEL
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
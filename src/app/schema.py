from pydantic import BaseModel,Field,EmailStr,HttpUrl,TypeAdapter,ValidationError
from datetime import datetime
from typing import Literal, Optional
from langchain_core.output_parsers import PydanticOutputParser


class EmailItem(BaseModel):
    email_id: str
    from_: str
    subject: str
    date: Optional[datetime]
    body: str


from pydantic import BaseModel, Field, EmailStr, field_validator
from typing import Optional, Literal

class DetailsFinder(BaseModel):
    role: Literal["ML Intern","ML Junior","MERN Intern","MERN Junior","OTHER"]

    user_name: Optional[str] = Field(default=None, title="Name of the user")
    email: Optional[EmailStr] = Field(default=None, title="Email address of the user")
    phone_number: Optional[str] = Field(default=None, title="Phone number of the user")
    linkedIn: Optional[str] = Field(default=None, title="LinkedIn URL of the user")
    user_github: Optional[str] = Field(default=None, title="GitHub URL of the user")
    # experience: Optional[str] = Field(default=None, title="Experience of the user")
    # skills: Optional[str] = Field(default=None, title="Skills of the user")
    # project_topics: Optional[str] = Field(default=None, title="Project topics of the user")
    # education: Optional[str] = Field(default=None, title="Education of the user")

    # Safety: convert "null" strings to None if LLM misbehaves
    @field_validator(
        "user_name",
        "email",
        "phone_number",
        "linkedIn",
        "user_github",
        # "experience",
        # "skills",
        # "project_topics",
        # "education",
        mode="before",
    )
    
    @classmethod
    def normalize_null_strings(cls, v):
        if isinstance(v, str) and v.lower() == "null":
            return None
        return v


classification_parser = PydanticOutputParser(pydantic_object=DetailsFinder)


class CheckTask(BaseModel):
    user_name: Optional[str] = Field(default=None, title="Name of the user")
    email: Optional[EmailStr] = Field(default=None, title="Email address of the user.")
    phone_number: Optional[str] = Field(default=None, title="Phone number of the user.")
    github_task_url: Optional[HttpUrl] = Field(default=None, title="GitHub task repository URL")

    @field_validator("email", mode="before")
    @classmethod
    def normalize_invalid_email(cls, value):
        if value is None:
            return None
        try:
            return TypeAdapter(EmailStr).validate_python(value)
        except ValidationError:
            return None

check_task_parser = PydanticOutputParser(pydantic_object=CheckTask)

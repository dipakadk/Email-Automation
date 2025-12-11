from pydantic import BaseModel, ConfigDict,Field,EmailStr
from datetime import datetime
from typing import Literal, Optional
from langchain_core.output_parsers import PydanticOutputParser


class EmailItem(BaseModel):
    email_id: str
    from_: str
    subject: str
    date: Optional[datetime]
    body: str


class ClassifiedEmail(EmailItem):
    label: Literal['ML', 'FULL_STACK', 'OTHER']
    reply_subject: str
    reply_body: str



class DetailsFinder(BaseModel):
    role: Literal["ML","FULL_STACK","OTHER"]
    user_name: str = Field(title="Name of the user")
    email: Optional[EmailStr] = Field(default=None, title="Email address of the user.")
    phone_number: Optional[str] = Field(default=None, title="Phone number of the user.")

classification_parser = PydanticOutputParser(pydantic_object=DetailsFinder)
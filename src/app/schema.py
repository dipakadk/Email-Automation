from pydantic import BaseModel,Field,EmailStr,HttpUrl
from datetime import datetime
from typing import Literal, Optional
from langchain_core.output_parsers import PydanticOutputParser


class EmailItem(BaseModel):
    email_id: str
    from_: str
    subject: str
    date: Optional[datetime]
    body: str


class DetailsFinder(BaseModel):
    role: Literal["ML Intern","ML Junior","MERN Intern","MERN Junior","OTHER"]
    user_name: str = Field(title="Name of the user")
    email: Optional[EmailStr] = Field(default=None, title="Email address of the user.")
    phone_number: Optional[str] = Field(default=None, title="Phone number of the user.")
    linkedIn: Optional[str] = Field(default=None, title="Linkedin url of the user.")
    user_github: Optional[str] = Field(default=None, title="Githuburl of the user.")



classification_parser = PydanticOutputParser(pydantic_object=DetailsFinder)




class CheckTask(BaseModel):
    user_name: Optional[str] = Field(default=None, title="Name of the user")
    email: Optional[EmailStr] = Field(default=None, title="Email address of the user.")
    phone_number: Optional[str] = Field(default=None, title="Phone number of the user.")
    github_task_url: Optional[HttpUrl] = Field(default=None, title="GitHub task repository URL")

check_task_parser = PydanticOutputParser(pydantic_object=CheckTask)

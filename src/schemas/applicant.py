from typing import List, Optional
from pydantic import BaseModel

class ApplicantResponse(BaseModel):
    id: Optional[str] = None
    name: Optional[str] = None
    email: str
    phone: Optional[str] = None
    linkedin: Optional[str] = None
    github: Optional[str] = None
    task_repo: Optional[str] = None
    created_at: Optional[str] = None

from sqlalchemy import Column, Integer, String, DateTime
from sqlalchemy.ext.declarative import declarative_base
from datetime import datetime
from src.utils.datetime_utils import utcnow
Base = declarative_base()

class Applicant(Base):
    __tablename__ = "applicants"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String, nullable=False)
    email = Column(String, nullable=False, unique=True)
    phone = Column(String, nullable=True)
    user_github = Column(String, nullable=True)
    task_repo = Column(String, nullable=True)
    created_at = Column(DateTime, default=utcnow)

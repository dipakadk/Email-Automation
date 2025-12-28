from src.db.database import SessionLocal
from src.db.models import Applicant
from typing import List, Optional
from src.db.database import SessionLocal



def save_applicant(name, email, phone):
    db = SessionLocal()
    try:
        applicant = Applicant(
            name=name,
            email=email,
            phone=phone
        )
        db.add(applicant)
        db.commit()
    finally:
        db.close()


def get_applicant_by_email(email: str) -> Optional[Applicant]:
    db = SessionLocal()
    try:
        return db.query(Applicant).filter(Applicant.email == email).first()
    finally:
        db.close()


def get_all_applicants() -> List[Applicant]:
    db = SessionLocal()
    try:
        return db.query(Applicant).order_by(Applicant.created_at.desc()).all()
    finally:
        db.close()


def get_applicant_by_phone(phone: str) -> Optional[Applicant]:
    db = SessionLocal()
    try:
        return db.query(Applicant).filter(Applicant.phone == phone).first()
    finally:
        db.close()

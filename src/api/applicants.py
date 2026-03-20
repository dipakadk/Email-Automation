from typing import List

from fastapi import APIRouter

from src.db.database import (
    delete_all_applicants,
    fetch_all_applicants,
    fetch_applicants_last_n_days,
)
from src.schemas.applicant import ApplicantResponse

router = APIRouter()


def _serialize(r: dict) -> dict:
    return {
        "id": str(r.get("_id")),
        "name": r.get("name"),
        "email": r.get("email"),
        "phone": r.get("phone"),
        "linkedin": r.get("linkedin"),
        "github": r.get("user_github"),
        "task_repo": r.get("task_repo"),
        "experience": r.get("experience"),
        "skills": r.get("skills"),
        "project_topics": r.get("project_topics"),
        "education": r.get("education"),
        "created_at": (
            r.get("created_at").isoformat() if r.get("created_at") else None
        ),
    }


@router.get("", response_model=List[ApplicantResponse])
def get_recent_applicants(days: int = 1):
    """Fetch applicants who applied within the last N days."""
    rows = fetch_applicants_last_n_days(days)
    return [_serialize(r) for r in rows]


@router.get("/all", response_model=List[ApplicantResponse])
def get_all_applicants():
    """Fetch every applicant in the database."""
    rows = fetch_all_applicants()
    return [_serialize(r) for r in rows]


@router.delete("/delete")
def delete_all():
    """Permanently delete all applicant records."""
    delete_all_applicants()
    return {"message": "All applicants deleted."}

from fastapi import APIRouter

router = APIRouter()


@router.get("")
def schedule_interview():
    """Schedule an interview for an applicant. (stub — implement me)"""
    return {"message": "Interview scheduling not yet implemented."}

from fastapi import HTTPException, status


class ServiceAlreadyRunningError(HTTPException):
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email service is already running.",
        )


class ServiceNotRunningError(HTTPException):
    def __init__(self):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email service is not currently running.",
        )


class ApplicantNotFoundError(HTTPException):
    def __init__(self, applicant_id: str):
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Applicant with id '{applicant_id}' not found.",
        )

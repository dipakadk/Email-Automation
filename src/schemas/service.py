from typing import Optional
from pydantic import BaseModel, Field

class ServiceStartRequest(BaseModel):
    interval: int = Field(
        default=10,
        ge=5,
        le=3600,
        description="Polling interval in seconds (5–3600).",
    )


class ServiceStatusResponse(BaseModel):
    running: bool
    message: str
    interval: Optional[int] = None

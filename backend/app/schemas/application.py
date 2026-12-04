import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.application import ApplicationStatus
from app.schemas.job import JobRead


class ApplicationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    status: ApplicationStatus
    match_score: float | None
    match_reasoning: str | None
    notes: str | None
    created_at: datetime
    updated_at: datetime
    job: JobRead
    cv_document_id: uuid.UUID | None
    cover_letter_document_id: uuid.UUID | None


class MatchRequest(BaseModel):
    job_id: uuid.UUID


class MatchAllResult(BaseModel):
    matched: int


class ApplicationUpdate(BaseModel):
    status: ApplicationStatus | None = None
    notes: str | None = None

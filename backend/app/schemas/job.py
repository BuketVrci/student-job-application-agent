import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.models.job import JobSource


class JobRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    source: JobSource
    title: str
    company: str
    location: str | None
    remote: bool
    description: str
    url: str
    posted_at: datetime | None
    fetched_at: datetime


class JobFetchResult(BaseModel):
    new: int
    updated: int
    total: int

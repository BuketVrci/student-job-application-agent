from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from app.models.job import JobSource


@dataclass
class NormalizedJob:
    external_id: str
    source: JobSource
    title: str
    company: str
    location: str | None
    remote: bool
    description: str
    url: str
    posted_at: datetime | None
    raw_json: dict


class JobSourceConnector(ABC):
    source: JobSource

    @abstractmethod
    async def fetch_jobs(self, search_terms: list[str]) -> list[NormalizedJob]:
        ...

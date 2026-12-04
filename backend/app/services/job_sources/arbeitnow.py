from datetime import datetime, timezone

import httpx

from app.models.job import JobSource
from app.services.job_sources.base import JobSourceConnector, NormalizedJob

MAX_PAGES = 2


class ArbeitnowSource(JobSourceConnector):
    source = JobSource.ARBEITNOW
    BASE_URL = "https://www.arbeitnow.com/api/job-board-api"

    async def fetch_jobs(self, search_terms: list[str]) -> list[NormalizedJob]:
        jobs: list[NormalizedJob] = []
        lowered_terms = [term.lower() for term in search_terms]
        async with httpx.AsyncClient(timeout=20.0) as http_client:
            for page in range(1, MAX_PAGES + 1):
                response = await http_client.get(self.BASE_URL, params={"page": page})
                response.raise_for_status()
                data = response.json().get("data", [])
                if not data:
                    break
                jobs.extend(
                    self._normalize(item) for item in data if self._matches(item, lowered_terms)
                )
        return jobs

    def _matches(self, item: dict, lowered_terms: list[str]) -> bool:
        haystack = " ".join(
            [item.get("title", ""), *item.get("tags", []), *item.get("job_types", [])]
        ).lower()
        return any(term in haystack for term in lowered_terms)

    def _normalize(self, item: dict) -> NormalizedJob:
        created_at = item.get("created_at")
        posted_at = datetime.fromtimestamp(created_at, tz=timezone.utc) if created_at else None
        return NormalizedJob(
            external_id=item["slug"],
            source=self.source,
            title=item.get("title", ""),
            company=item.get("company_name", ""),
            location=item.get("location") or None,
            remote=bool(item.get("remote", False)),
            description=item.get("description", ""),
            url=item.get("url", ""),
            posted_at=posted_at,
            raw_json=item,
        )

from datetime import datetime

import httpx

from app.models.job import JobSource
from app.services.job_sources.base import JobSourceConnector, NormalizedJob

MAX_PAGES_PER_TERM = 1
RESULTS_PER_PAGE = 20


class AdzunaSource(JobSourceConnector):
    source = JobSource.ADZUNA
    BASE_URL = "https://api.adzuna.com/v1/api/jobs"

    def __init__(self, app_id: str, app_key: str, country: str) -> None:
        self.app_id = app_id
        self.app_key = app_key
        self.country = country

    @property
    def configured(self) -> bool:
        return bool(self.app_id and self.app_key)

    async def fetch_jobs(self, search_terms: list[str]) -> list[NormalizedJob]:
        if not self.configured:
            return []

        jobs: list[NormalizedJob] = []
        async with httpx.AsyncClient(timeout=20.0) as http_client:
            for term in search_terms:
                for page in range(1, MAX_PAGES_PER_TERM + 1):
                    response = await http_client.get(
                        f"{self.BASE_URL}/{self.country}/search/{page}",
                        params={
                            "app_id": self.app_id,
                            "app_key": self.app_key,
                            "results_per_page": RESULTS_PER_PAGE,
                            "what": term,
                            "content-type": "application/json",
                        },
                    )
                    response.raise_for_status()
                    results = response.json().get("results", [])
                    if not results:
                        break
                    jobs.extend(self._normalize(item) for item in results)
        return jobs

    def _normalize(self, item: dict) -> NormalizedJob:
        created = item.get("created")
        posted_at = datetime.fromisoformat(created.replace("Z", "+00:00")) if created else None
        title = item.get("title", "")
        description = item.get("description", "")
        return NormalizedJob(
            external_id=str(item["id"]),
            source=self.source,
            title=title,
            company=(item.get("company") or {}).get("display_name", ""),
            location=(item.get("location") or {}).get("display_name"),
            remote="remote" in title.lower() or "remote" in description.lower(),
            description=description,
            url=item.get("redirect_url", ""),
            posted_at=posted_at,
            raw_json=item,
        )

"""On-demand job imports and a read-only US preview."""

import argparse
import asyncio
from datetime import datetime

import httpx
from pydantic import BaseModel, Field, HttpUrl, ValidationError

from app.core.config import get_settings
from app.models.job import JobSource
from app.services.job_sources.base import JobSourceConnector, NormalizedJob
from app.services.job_sources.fetch import DEFAULT_SEARCH_TERMS, fetch_and_store_jobs

US_TERMS = ["intern", "internship"]
BASE_URL = "https://api.thejobsapi.com/v1"


class _Posting(BaseModel):
    id: int = Field(gt=0)
    title: str = Field(min_length=1, max_length=255)
    organization: str = Field(min_length=1, max_length=255)
    url: HttpUrl
    locations: list[dict]
    remote: bool = False
    description_text: str | None = None
    posted_at: datetime | None = None


class TheJobsApiSource(JobSourceConnector):
    source = JobSource.THEJOBSAPI

    def __init__(self, country: str, *, sample: bool = False) -> None:
        if country not in {"US", "DE"} or (sample and country != "US"):
            raise ValueError("Use US for the sample, or US or DE for an account search")
        self.country = country
        self.sample = sample

    async def fetch_jobs(self, search_terms: list[str]) -> list[NormalizedJob]:
        headers = {}
        if self.sample:
            # The demo accepts a single title filter and already includes descriptions.
            endpoint = f"{BASE_URL}/demo/jobs"
            params = {"title": "intern"}
        else:
            key = get_settings().thejobsapi_key
            if not key or not key.get_secret_value().strip():
                raise ValueError("Set THEJOBSAPI_KEY on the backend for account searches")
            headers["Authorization"] = f"Bearer {key.get_secret_value().strip()}"
            endpoint = f"{BASE_URL}/jobs"
            params = {
                "country": self.country,
                "title": " OR ".join(search_terms),
                "description": "text",
            }

        jobs = {}
        pages, page_size = (5, 100) if self.sample else (2, 20)
        remaining = pages * page_size
        async with httpx.AsyncClient(timeout=20.0) as client:
            for _ in range(pages):
                limit = min(remaining, page_size)
                params["limit"] = str(limit)
                response = await client.get(endpoint, params=params, headers=headers)
                response.raise_for_status()
                data = response.json()
                if not isinstance(data, dict) or not isinstance(data.get("jobs"), list):
                    raise ValueError("Unexpected response from The Jobs API")
                sample = data.get("sample")
                if self.sample and "cursor" not in params and isinstance(sample, dict):
                    size = sample.get("size")
                    if isinstance(size, int) and size >= 0:
                        remaining = min(remaining, size)
                for item in data["jobs"][: min(remaining, limit)]:
                    if job := self._normalize(item):
                        jobs[job.external_id] = job
                remaining -= len(data["jobs"])
                cursor = data.get("next_cursor")
                if remaining <= 0 or not cursor or cursor == params.get("cursor"):
                    break
                if not isinstance(cursor, str):
                    raise ValueError("Invalid jobs cursor")
                params["cursor"] = cursor
        return list(jobs.values())

    def _normalize(self, item: dict) -> NormalizedJob | None:
        if not isinstance(item, dict) or item.get("status") != "active":
            return None
        try:
            posting = _Posting.model_validate(item)
        except ValidationError:
            return None
        places = [p for p in posting.locations if p.get("country") == self.country]
        if not places or len(str(posting.url)) > 1024:
            return None
        location = next((p["label"] for p in places if isinstance(p.get("label"), str)), None)
        return NormalizedJob(
            external_id=str(posting.id),
            source=self.source,
            title=posting.title,
            company=posting.organization,
            location=location[:255] if location else self.country,
            remote=posting.remote,
            description=posting.description_text or "",
            url=str(posting.url),
            posted_at=posting.posted_at,
            raw_json=item,
        )


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--sample", action="store_true", help="Try with free sample jobs")
    mode.add_argument("--account", choices=("US", "DE"), help="Connect your account and import")
    args = parser.parse_args()
    source = TheJobsApiSource(args.account or "US", sample=args.sample)
    try:
        if args.sample:
            jobs = await source.fetch_jobs(US_TERMS)
            print(f"{len(jobs)} sample matches (nothing saved)")
            for job in jobs[:5]:
                print(f"{job.title} at {job.company} ({job.location}) {job.url}")
            return

        from app.db.session import AsyncSessionLocal

        terms = US_TERMS if args.account == "US" else DEFAULT_SEARCH_TERMS
        async with AsyncSessionLocal() as db:
            print(await fetch_and_store_jobs(db, [source], search_terms=terms))
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 429:
            try:
                problem = exc.response.json()
            except ValueError:
                problem = {}
            if isinstance(problem, dict) and problem.get("quota_exceeded"):
                parser.error("The Jobs API allowance is exhausted (HTTP 429)")
            parser.error("The Jobs API rate limit was reached (HTTP 429). Try again later.")
        parser.error(f"The Jobs API returned HTTP {exc.response.status_code}")
    except httpx.RequestError:
        parser.error("Could not reach The Jobs API")
    except ValueError as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    asyncio.run(main())

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.models.job import Job
from app.services.job_sources.adzuna import AdzunaSource
from app.services.job_sources.arbeitnow import ArbeitnowSource
from app.services.job_sources.base import JobSourceConnector, NormalizedJob

DEFAULT_SEARCH_TERMS = ["werkstudent", "praktikum"]


def build_sources() -> list[JobSourceConnector]:
    settings = get_settings()
    return [
        ArbeitnowSource(),
        AdzunaSource(settings.adzuna_app_id, settings.adzuna_app_key, settings.adzuna_country),
    ]


async def fetch_and_store_jobs(
    db: AsyncSession,
    sources: list[JobSourceConnector] | None = None,
    *,
    search_terms: list[str] | None = None,
) -> dict[str, int]:
    new_count = 0
    updated_count = 0
    for source in sources if sources is not None else build_sources():
        for normalized in await source.fetch_jobs(search_terms or DEFAULT_SEARCH_TERMS):
            if await _upsert_job(db, normalized):
                new_count += 1
            else:
                updated_count += 1
    await db.commit()
    return {"new": new_count, "updated": updated_count, "total": new_count + updated_count}


async def _upsert_job(db: AsyncSession, normalized: NormalizedJob) -> bool:
    result = await db.execute(
        select(Job).where(
            Job.source == normalized.source, Job.external_id == normalized.external_id
        )
    )
    job = result.scalar_one_or_none()
    is_new = job is None
    if job is None:
        job = Job(source=normalized.source, external_id=normalized.external_id)
        db.add(job)

    job.title = normalized.title
    job.company = normalized.company
    job.location = normalized.location
    job.remote = normalized.remote
    job.description = normalized.description
    job.url = normalized.url
    job.posted_at = normalized.posted_at
    job.raw_json = normalized.raw_json
    await db.flush()
    return is_new

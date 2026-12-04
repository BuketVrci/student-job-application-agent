from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.job import Job
from app.models.user import User
from app.schemas.job import JobFetchResult, JobRead
from app.services.job_sources.fetch import fetch_and_store_jobs

router = APIRouter()


@router.get("", response_model=list[JobRead])
async def list_jobs(
    remote: bool | None = None,
    search: str | None = None,
    limit: int = Query(50, le=200),
    offset: int = Query(0, ge=0),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Job]:
    stmt = select(Job).order_by(Job.posted_at.desc().nullslast(), Job.fetched_at.desc())
    if remote is not None:
        stmt = stmt.where(Job.remote == remote)
    if search:
        pattern = f"%{search}%"
        stmt = stmt.where(Job.title.ilike(pattern) | Job.company.ilike(pattern))
    stmt = stmt.offset(offset).limit(limit)

    result = await db.execute(stmt)
    return list(result.scalars().all())


@router.post("/fetch", response_model=JobFetchResult)
async def fetch_jobs(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> JobFetchResult:
    result = await fetch_and_store_jobs(db)
    return JobFetchResult(**result)

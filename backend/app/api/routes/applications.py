import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import get_current_user
from app.db.session import get_db
from app.models.application import Application
from app.models.job import Job
from app.models.profile import StudentProfile
from app.models.user import User
from app.schemas.application import (
    ApplicationRead,
    ApplicationUpdate,
    MatchAllResult,
    MatchRequest,
)
from app.services.matching.match import compute_match

router = APIRouter()


async def _get_profile(db: AsyncSession, user: User) -> StudentProfile:
    result = await db.execute(select(StudentProfile).where(StudentProfile.user_id == user.id))
    profile = result.scalar_one_or_none()
    if profile is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Complete your profile before matching")
    return profile


async def _upsert_match(
    db: AsyncSession, user: User, job: Job, profile: StudentProfile
) -> Application:
    result = await db.execute(
        select(Application).where(Application.user_id == user.id, Application.job_id == job.id)
    )
    application = result.scalar_one_or_none()
    score, reasoning = await compute_match(profile, job)
    if application is None:
        application = Application(user_id=user.id, job_id=job.id)
        db.add(application)
    application.match_score = score
    application.match_reasoning = reasoning
    await db.flush()
    return application


@router.post("/match", response_model=ApplicationRead)
async def match_job(
    payload: MatchRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Application:
    job = await db.get(Job, payload.job_id)
    if job is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Job not found")

    profile = await _get_profile(db, current_user)
    application = await _upsert_match(db, current_user, job, profile)
    await db.commit()

    result = await db.execute(
        select(Application)
        .options(selectinload(Application.job))
        .where(Application.id == application.id)
    )
    return result.scalar_one()


@router.post("/match-all", response_model=MatchAllResult)
async def match_all_jobs(
    limit: int = Query(50, le=200),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MatchAllResult:
    profile = await _get_profile(db, current_user)

    already_matched = select(Application.job_id).where(Application.user_id == current_user.id)
    result = await db.execute(select(Job).where(Job.id.not_in(already_matched)).limit(limit))
    unmatched_jobs = result.scalars().all()

    for job in unmatched_jobs:
        await _upsert_match(db, current_user, job, profile)
    await db.commit()

    return MatchAllResult(matched=len(unmatched_jobs))


@router.get("", response_model=list[ApplicationRead])
async def list_applications(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[Application]:
    result = await db.execute(
        select(Application)
        .options(selectinload(Application.job))
        .where(Application.user_id == current_user.id)
        .order_by(Application.match_score.desc().nullslast())
    )
    return list(result.scalars().all())


async def get_owned_application(
    db: AsyncSession, user: User, application_id: uuid.UUID
) -> Application:
    result = await db.execute(
        select(Application)
        .options(selectinload(Application.job))
        .where(Application.id == application_id, Application.user_id == user.id)
    )
    application = result.scalar_one_or_none()
    if application is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Application not found")
    return application


@router.get("/{application_id}", response_model=ApplicationRead)
async def get_application(
    application_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Application:
    return await get_owned_application(db, current_user, application_id)


@router.patch("/{application_id}", response_model=ApplicationRead)
async def update_application(
    application_id: uuid.UUID,
    payload: ApplicationUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Application:
    application = await get_owned_application(db, current_user, application_id)
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(application, field, value)
    await db.commit()

    result = await db.execute(
        select(Application)
        .options(selectinload(Application.job))
        .where(Application.id == application.id)
    )
    return result.scalar_one()

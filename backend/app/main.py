from contextlib import asynccontextmanager

from apscheduler.schedulers.asyncio import AsyncIOScheduler
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.routes import applications, auth, documents, jobs, profile
from app.core.config import get_settings
from app.db.session import AsyncSessionLocal
from app.services.job_sources.fetch import fetch_and_store_jobs

settings = get_settings()


async def _scheduled_job_fetch() -> None:
    async with AsyncSessionLocal() as session:
        await fetch_and_store_jobs(session)


@asynccontextmanager
async def lifespan(app: FastAPI):
    scheduler = AsyncIOScheduler()
    scheduler.add_job(
        _scheduled_job_fetch,
        "interval",
        minutes=settings.job_fetch_interval_minutes,
        id="fetch_jobs",
    )
    scheduler.start()
    try:
        yield
    finally:
        scheduler.shutdown(wait=False)


app = FastAPI(title="Student Job Application Agent API", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router, prefix="/auth", tags=["auth"])
app.include_router(profile.router, prefix="/profile", tags=["profile"])
app.include_router(jobs.router, prefix="/jobs", tags=["jobs"])
app.include_router(applications.router, prefix="/applications", tags=["applications"])
app.include_router(documents.router, prefix="/documents", tags=["documents"])


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}

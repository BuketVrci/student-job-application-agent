import asyncio
import os
from collections.abc import AsyncGenerator
from urllib.parse import urlsplit, urlunsplit

import asyncpg
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

# Redirect DATABASE_URL to a dedicated "<db>_test" database *before* anything
# imports app.db.session / app.core.config, so the app's cached Settings and
# engine are built against the test database, not whatever a developer is
# running the app against locally. Without this, running pytest truncates
# the same database the dev server uses.
_DEV_DATABASE_URL = os.environ.get(
    "DATABASE_URL",
    "postgresql+asyncpg://jobagent:jobagent@postgres:5432/job_application_agent",
)


def _test_database_url(url: str) -> tuple[str, str]:
    plain = url.replace("postgresql+asyncpg://", "postgresql://", 1)
    parts = urlsplit(plain)
    test_db_name = f"{parts.path.lstrip('/')}_test"
    test_url = urlunsplit(parts._replace(path=f"/{test_db_name}"))
    return test_url.replace("postgresql://", "postgresql+asyncpg://", 1), test_db_name


_TEST_DATABASE_URL, _TEST_DB_NAME = _test_database_url(_DEV_DATABASE_URL)
os.environ["DATABASE_URL"] = _TEST_DATABASE_URL


async def _bootstrap_test_database() -> None:
    plain = _DEV_DATABASE_URL.replace("postgresql+asyncpg://", "postgresql://", 1)
    admin_parts = urlsplit(plain)
    admin_conn = await asyncpg.connect(
        user=admin_parts.username,
        password=admin_parts.password,
        host=admin_parts.hostname,
        port=admin_parts.port or 5432,
        database="postgres",
    )
    try:
        exists = await admin_conn.fetchval(
            "SELECT 1 FROM pg_database WHERE datname = $1", _TEST_DB_NAME
        )
        if not exists:
            await admin_conn.execute(f'CREATE DATABASE "{_TEST_DB_NAME}"')
    finally:
        await admin_conn.close()

    import app.models  # noqa: F401  (registers all tables on Base.metadata)
    from app.db.base import Base

    test_engine = create_async_engine(_TEST_DATABASE_URL)
    async with test_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    await test_engine.dispose()


asyncio.run(_bootstrap_test_database())

from app.db.session import AsyncSessionLocal, engine  # noqa: E402
from app.main import app  # noqa: E402


@pytest_asyncio.fixture(autouse=True)
async def _clean_database() -> AsyncGenerator[None, None]:
    # Each test runs in its own event loop, but the engine's pooled asyncpg
    # connections are bound to whichever loop created them. Dispose first so
    # every test starts with connections fresh to its own loop.
    await engine.dispose()
    async with AsyncSessionLocal() as session:
        await session.execute(
            text(
                "TRUNCATE TABLE applications, documents, student_profiles, users, jobs "
                "RESTART IDENTITY CASCADE"
            )
        )
        await session.commit()
    yield


@pytest_asyncio.fixture
async def client() -> AsyncGenerator[AsyncClient, None]:
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as async_client:
        yield async_client


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session

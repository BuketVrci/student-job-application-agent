import httpx
import respx
from httpx import Response

from app.models.job import JobSource as JobSourceEnum
from app.services.job_sources.adzuna import AdzunaSource
from app.services.job_sources.arbeitnow import ArbeitnowSource
from app.services.job_sources.base import NormalizedJob
from app.services.job_sources.fetch import fetch_and_store_jobs

ARBEITNOW_PAGE_1 = {
    "data": [
        {
            "slug": "werkstudent-backend-123",
            "company_name": "Acme GmbH",
            "title": "Werkstudent Backend Engineer",
            "description": "Join our backend team.",
            "remote": True,
            "url": "https://www.arbeitnow.com/jobs/werkstudent-backend-123",
            "tags": ["python"],
            "job_types": ["Werkstudent"],
            "location": "Berlin, Germany",
            "created_at": 1700000000,
        },
        {
            "slug": "senior-sales-999",
            "company_name": "Other GmbH",
            "title": "Senior Sales Manager",
            "description": "Not relevant.",
            "remote": False,
            "url": "https://www.arbeitnow.com/jobs/senior-sales-999",
            "tags": [],
            "job_types": ["Full-time"],
            "location": "Munich, Germany",
            "created_at": 1700000001,
        },
    ]
}

ADZUNA_RESULTS = {
    "results": [
        {
            "id": "555",
            "title": "Praktikum Data Science",
            "company": {"display_name": "Data GmbH"},
            "location": {"display_name": "Hamburg, Germany"},
            "description": "Data internship.",
            "redirect_url": "https://adzuna.example/job/555",
            "created": "2024-01-01T12:00:00Z",
        }
    ]
}


def _arbeitnow_responder(request: httpx.Request) -> Response:
    page = request.url.params.get("page", "1")
    if page == "1":
        return Response(200, json=ARBEITNOW_PAGE_1)
    return Response(200, json={"data": []})


async def test_arbeitnow_source_filters_and_normalizes() -> None:
    with respx.mock:
        respx.get(ArbeitnowSource.BASE_URL).mock(side_effect=_arbeitnow_responder)
        jobs = await ArbeitnowSource().fetch_jobs(["werkstudent"])

    assert len(jobs) == 1
    assert jobs[0].external_id == "werkstudent-backend-123"
    assert jobs[0].source == JobSourceEnum.ARBEITNOW
    assert jobs[0].company == "Acme GmbH"
    assert jobs[0].remote is True


async def test_adzuna_source_fetches_when_configured() -> None:
    source = AdzunaSource(app_id="test-id", app_key="test-key", country="de")
    with respx.mock:
        respx.get(f"{AdzunaSource.BASE_URL}/de/search/1").mock(
            return_value=Response(200, json=ADZUNA_RESULTS)
        )
        jobs = await source.fetch_jobs(["praktikum"])

    assert len(jobs) == 1
    assert jobs[0].external_id == "555"
    assert jobs[0].source == JobSourceEnum.ADZUNA
    assert jobs[0].company == "Data GmbH"
    assert jobs[0].location == "Hamburg, Germany"


async def test_adzuna_source_skips_when_not_configured() -> None:
    source = AdzunaSource(app_id="", app_key="", country="de")
    with respx.mock:
        jobs = await source.fetch_jobs(["praktikum"])
    assert jobs == []


class _StubSource:
    def __init__(self, jobs: list[NormalizedJob]) -> None:
        self._jobs = jobs

    async def fetch_jobs(self, search_terms: list[str]) -> list[NormalizedJob]:
        return self._jobs


def _normalized_job(external_id: str, title: str) -> NormalizedJob:
    return NormalizedJob(
        external_id=external_id,
        source=JobSourceEnum.ARBEITNOW,
        title=title,
        company="Acme GmbH",
        location="Berlin, Germany",
        remote=True,
        description="Join our backend team.",
        url=f"https://www.arbeitnow.com/jobs/{external_id}",
        posted_at=None,
        raw_json={},
    )


async def test_fetch_and_store_jobs_inserts_then_updates(db_session) -> None:
    stub = _StubSource([_normalized_job("job-1", "Werkstudent Backend Engineer")])

    first = await fetch_and_store_jobs(db_session, sources=[stub])
    assert first == {"new": 1, "updated": 0, "total": 1}

    stub_updated = _StubSource([_normalized_job("job-1", "Werkstudent Backend Engineer (Updated)")])
    second = await fetch_and_store_jobs(db_session, sources=[stub_updated])
    assert second == {"new": 0, "updated": 1, "total": 1}


async def _register_and_get_token(client, email: str = "jobs@example.com") -> str:
    await client.post(
        "/auth/register",
        json={"email": email, "password": "supersecret123", "full_name": "Jobs Tester"},
    )
    login = await client.post("/auth/login", json={"email": email, "password": "supersecret123"})
    return login.json()["access_token"]


async def test_list_jobs_requires_auth(client) -> None:
    response = await client.get("/jobs")
    assert response.status_code == 401


async def test_fetch_and_list_jobs_via_api(client) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    with respx.mock:
        respx.get(ArbeitnowSource.BASE_URL).mock(side_effect=_arbeitnow_responder)
        # Adzuna is unconfigured in the test environment, so it fetches nothing.
        fetch_response = await client.post("/jobs/fetch", headers=headers)

    assert fetch_response.status_code == 200
    assert fetch_response.json() == {"new": 1, "updated": 0, "total": 1}

    list_response = await client.get("/jobs", headers=headers)
    assert list_response.status_code == 200
    jobs = list_response.json()
    assert len(jobs) == 1
    assert jobs[0]["title"] == "Werkstudent Backend Engineer"

    search_response = await client.get("/jobs", params={"search": "Sales"}, headers=headers)
    assert search_response.json() == []

import httpx
import pytest
import respx
from pydantic import SecretStr
from sqlalchemy import select

from app.core.config import get_settings
from app.models.job import Job, JobSource
from app.services.job_sources.fetch import build_sources
from app.services.job_sources.thejobsapi import BASE_URL, TheJobsApiSource, main

POSTING = {
    "id": 42,
    "title": "Engineering Intern",
    "organization": "Example Labs",
    "status": "active",
    "url": "https://example.org/jobs/42",
    "locations": [{"country": "US", "label": "Austin, TX"}],
    "posted_at": "2026-12-02T10:00:00Z",
    "description_text": "Summer internship",
}


async def test_sample_is_explicit_keyless_and_read_only(monkeypatch, capsys, db_session):
    monkeypatch.setattr(get_settings(), "thejobsapi_key", SecretStr("test-only"))
    assert JobSource.THEJOBSAPI not in {source.source for source in build_sources()}
    monkeypatch.setattr("sys.argv", ["thejobsapi", "--sample"])
    with respx.mock:
        route = respx.get(f"{BASE_URL}/demo/jobs").mock(
            return_value=httpx.Response(
                200, json={"jobs": [POSTING], "sample": {"size": 1}, "next_cursor": "more"}
            )
        )
        await main()
    assert route.call_count == 1
    assert "authorization" not in route.calls[0].request.headers
    assert "Engineering Intern" in capsys.readouterr().out
    assert await db_session.scalar(select(Job)) is None


async def test_account_import_paginates_and_updates_by_id(monkeypatch, db_session):
    monkeypatch.setattr(get_settings(), "thejobsapi_key", SecretStr("test-only"))
    monkeypatch.setattr("sys.argv", ["thejobsapi", "--account", "US"])
    invalid = [None, {}, {**POSTING, "id": 43, "url": "javascript:void(0)"}]
    with respx.mock:
        route = respx.get(f"{BASE_URL}/jobs").mock(
            side_effect=[
                httpx.Response(200, json={"jobs": [], "next_cursor": "a+b"}),
                httpx.Response(
                    200, json={"jobs": [*invalid, POSTING, POSTING], "next_cursor": "more"}
                ),
                httpx.Response(200, json={"jobs": [{**POSTING, "title": "Updated Intern"}]}),
            ]
        )
        await main()
        assert route.call_count == 2
        request = route.calls[1].request
        assert request.headers["authorization"] == "Bearer test-only"
        assert "test-only" not in str(request.url)
        assert request.url.params["cursor"] == "a+b"
        assert request.url.params["title"] == "intern OR internship"
        await main()
    job = (await db_session.scalars(select(Job))).one()
    assert job.source == JobSource.THEJOBSAPI and job.external_id == "42"
    assert job.title == "Updated Intern" and job.location == "Austin, TX"


async def test_invalid_options_and_request_failures(monkeypatch, capsys):
    with pytest.raises(ValueError):
        TheJobsApiSource("DE", sample=True)
    with pytest.raises(ValueError):
        TheJobsApiSource("XX")
    monkeypatch.setattr(get_settings(), "thejobsapi_key", None)
    with pytest.raises(ValueError, match="THEJOBSAPI_KEY"):
        await TheJobsApiSource("DE").fetch_jobs(["praktikum"])

    monkeypatch.setattr("sys.argv", ["thejobsapi", "--account", "DE"])
    monkeypatch.setattr(get_settings(), "thejobsapi_key", SecretStr("test-only"))
    with respx.mock:
        route = respx.get(f"{BASE_URL}/jobs").mock(
            side_effect=[
                *(httpx.Response(code, text="test-only") for code in (401, 402, 403, 503, 429)),
                httpx.Response(429, json={"quota_exceeded": "job"}),
                httpx.ReadTimeout("test-only"),
            ]
        )
        for error in ("401", "402", "403", "503", "rate limit", "allowance", "reach"):
            with pytest.raises(SystemExit):
                await main()
            message = capsys.readouterr().err
            assert error in message and "test-only" not in message
        assert route.call_count == 7

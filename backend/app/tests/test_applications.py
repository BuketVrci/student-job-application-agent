import respx
from httpx import Response

from app.models.job import Job, JobSource


async def _register_and_get_token(client, email: str = "match@example.com") -> str:
    await client.post(
        "/auth/register",
        json={"email": email, "password": "supersecret123", "full_name": "Match Tester"},
    )
    login = await client.post("/auth/login", json={"email": email, "password": "supersecret123"})
    return login.json()["access_token"]


async def _create_job(db_session, **overrides) -> Job:
    defaults = dict(
        external_id="job-1",
        source=JobSource.ARBEITNOW,
        title="Werkstudent Backend Engineer",
        company="Acme GmbH",
        location="Berlin, Germany",
        remote=True,
        description="Python and SQL experience wanted.",
        url="https://example.com/job-1",
    )
    defaults.update(overrides)
    job = Job(**defaults)
    db_session.add(job)
    await db_session.commit()
    await db_session.refresh(job)
    return job


def _mock_ollama(reasoning: str = "Great fit for your Python skills.") -> None:
    respx.post("http://ollama:11434/api/generate").mock(
        return_value=Response(200, json={"response": reasoning})
    )


async def test_match_job_creates_application(client, db_session) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    job = await _create_job(db_session)

    with respx.mock:
        _mock_ollama("Great fit for your Python skills.")
        response = await client.post(
            "/applications/match", json={"job_id": str(job.id)}, headers=headers
        )

    assert response.status_code == 200
    body = response.json()
    assert body["job"]["id"] == str(job.id)
    assert body["match_score"] > 0
    assert body["match_reasoning"] == "Great fit for your Python skills."
    assert body["status"] == "found"


async def test_match_job_falls_back_when_llm_unavailable(client, db_session) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    job = await _create_job(db_session)

    with respx.mock:
        respx.post("http://ollama:11434/api/generate").mock(return_value=Response(500))
        response = await client.post(
            "/applications/match", json={"job_id": str(job.id)}, headers=headers
        )

    assert response.status_code == 200
    assert response.json()["match_reasoning"]


async def test_match_job_requires_existing_job(client) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    response = await client.post(
        "/applications/match",
        json={"job_id": "00000000-0000-0000-0000-000000000000"},
        headers=headers,
    )
    assert response.status_code == 404


async def test_match_all_matches_unmatched_jobs_only(client, db_session) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    await _create_job(db_session, external_id="job-1", title="Werkstudent A")
    await _create_job(db_session, external_id="job-2", title="Werkstudent B")

    with respx.mock:
        _mock_ollama()
        first = await client.post("/applications/match-all", headers=headers)
    assert first.json() == {"matched": 2}

    with respx.mock:
        _mock_ollama()
        second = await client.post("/applications/match-all", headers=headers)
    assert second.json() == {"matched": 0}


async def test_list_applications_ranked_by_score(client, db_session) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    strong_job = await _create_job(
        db_session, external_id="strong", title="Werkstudent Python Engineer", location="Berlin"
    )
    weak_job = await _create_job(
        db_session,
        external_id="weak",
        title="Senior Sales Manager",
        location="Munich",
        remote=False,
    )

    with respx.mock:
        _mock_ollama()
        await client.post(
            "/applications/match", json={"job_id": str(strong_job.id)}, headers=headers
        )
        await client.post("/applications/match", json={"job_id": str(weak_job.id)}, headers=headers)

    response = await client.get("/applications", headers=headers)
    assert response.status_code == 200
    results = response.json()
    assert len(results) == 2
    assert results[0]["job"]["id"] == str(strong_job.id)
    assert results[0]["match_score"] >= results[1]["match_score"]


async def test_applications_require_auth(client) -> None:
    response = await client.get("/applications")
    assert response.status_code == 401


async def test_update_application_status(client, db_session) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    job = await _create_job(db_session)

    with respx.mock:
        _mock_ollama()
        match_response = await client.post(
            "/applications/match", json={"job_id": str(job.id)}, headers=headers
        )
    application_id = match_response.json()["id"]

    response = await client.patch(
        f"/applications/{application_id}", json={"status": "approved"}, headers=headers
    )
    assert response.status_code == 200
    assert response.json()["status"] == "approved"


async def test_update_application_notes(client, db_session) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    job = await _create_job(db_session)

    with respx.mock:
        _mock_ollama()
        match_response = await client.post(
            "/applications/match", json={"job_id": str(job.id)}, headers=headers
        )
    application_id = match_response.json()["id"]

    response = await client.patch(
        f"/applications/{application_id}",
        json={"notes": "Recruiter said they'll reply next week."},
        headers=headers,
    )
    assert response.status_code == 200
    body = response.json()
    assert body["notes"] == "Recruiter said they'll reply next week."
    assert body["status"] == "found"  # unset fields are left untouched


async def test_update_application_rejects_invalid_status(client, db_session) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    job = await _create_job(db_session)

    with respx.mock:
        _mock_ollama()
        match_response = await client.post(
            "/applications/match", json={"job_id": str(job.id)}, headers=headers
        )
    application_id = match_response.json()["id"]

    response = await client.patch(
        f"/applications/{application_id}", json={"status": "not_a_real_status"}, headers=headers
    )
    assert response.status_code == 422


async def test_update_application_requires_ownership(client, db_session) -> None:
    token = await _register_and_get_token(client, "owner2@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    job = await _create_job(db_session)

    with respx.mock:
        _mock_ollama()
        match_response = await client.post(
            "/applications/match", json={"job_id": str(job.id)}, headers=headers
        )
    application_id = match_response.json()["id"]

    other_token = await _register_and_get_token(client, "intruder2@example.com")
    other_headers = {"Authorization": f"Bearer {other_token}"}
    response = await client.patch(
        f"/applications/{application_id}", json={"status": "rejected"}, headers=other_headers
    )
    assert response.status_code == 404

import uuid

import respx
from httpx import Response
from sqlalchemy import select

from app.models.application import Application, ApplicationStatus
from app.models.document import Document, DocumentType
from app.models.job import Job, JobSource
from app.models.profile import StudentProfile


async def _register_and_get_token(client, email: str = "docs@example.com") -> str:
    await client.post(
        "/auth/register",
        json={"email": email, "password": "supersecret123", "full_name": "Docs Tester"},
    )
    login = await client.post("/auth/login", json={"email": email, "password": "supersecret123"})
    return login.json()["access_token"]


async def _get_user_id(db_session, email: str) -> uuid.UUID:
    from app.models.user import User

    result = await db_session.execute(select(User).where(User.email == email))
    return result.scalar_one().id


async def _setup_application_with_base_cv(
    client, db_session, email: str = "docs@example.com", company: str = "Acme GmbH"
):
    token = await _register_and_get_token(client, email)
    user_id = await _get_user_id(db_session, email)

    base_cv = Document(
        user_id=user_id,
        type=DocumentType.BASE_CV,
        language="en",
        file_path="storage/cvs/fake.pdf",
        original_filename="fake.pdf",
        content_text="Ada Lovelace. Experience: Python backend development, SQL databases.",
    )
    db_session.add(base_cv)
    await db_session.flush()

    result = await db_session.execute(
        select(StudentProfile).where(StudentProfile.user_id == user_id)
    )
    profile = result.scalar_one()
    profile.base_cv_document_id = base_cv.id

    job = Job(
        external_id="job-1",
        source=JobSource.ARBEITNOW,
        title="Werkstudent Backend Engineer",
        company=company,
        location="Berlin, Germany",
        remote=True,
        description="Python and SQL experience wanted.",
        url="https://example.com/job-1",
    )
    db_session.add(job)
    await db_session.flush()

    application = Application(user_id=user_id, job_id=job.id, status=ApplicationStatus.FOUND)
    db_session.add(application)
    await db_session.commit()
    await db_session.refresh(application)

    return token, application


def _mock_ollama(text: str = "Tailored content for this student and job.") -> None:
    respx.post("http://ollama:11434/api/generate").mock(
        return_value=Response(200, json={"response": text})
    )


async def test_generate_cv_requires_base_cv(client) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    response = await client.post(
        "/documents/generate/cv",
        json={"application_id": str(uuid.uuid4())},
        headers=headers,
    )
    # No application exists yet either, so this should 404 before the base-CV check.
    assert response.status_code == 404


async def test_generate_cv_returns_content(client, db_session) -> None:
    token, application = await _setup_application_with_base_cv(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}

    with respx.mock:
        _mock_ollama("Tailored CV text.")
        response = await client.post(
            "/documents/generate/cv",
            json={"application_id": str(application.id)},
            headers=headers,
        )

    assert response.status_code == 200
    body = response.json()
    assert body["content"] == "Tailored CV text."
    assert body["language"] == "en"


async def test_generate_cv_falls_back_to_503_when_llm_unavailable(client, db_session) -> None:
    token, application = await _setup_application_with_base_cv(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}

    with respx.mock:
        respx.post("http://ollama:11434/api/generate").mock(return_value=Response(500))
        response = await client.post(
            "/documents/generate/cv",
            json={"application_id": str(application.id)},
            headers=headers,
        )

    assert response.status_code == 503


async def test_generate_cover_letter_returns_content(client, db_session) -> None:
    token, application = await _setup_application_with_base_cv(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}

    with respx.mock:
        _mock_ollama("Dear hiring manager, ...")
        response = await client.post(
            "/documents/generate/cover-letter",
            json={"application_id": str(application.id)},
            headers=headers,
        )

    assert response.status_code == 200
    assert response.json()["content"] == "Dear hiring manager, ..."


async def test_generate_email_draft_returns_content(client, db_session) -> None:
    token, application = await _setup_application_with_base_cv(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}

    with respx.mock:
        _mock_ollama("Subject: Application for Werkstudent role\n\nDear Hiring Team, ...")
        response = await client.post(
            "/documents/generate/email",
            json={"application_id": str(application.id)},
            headers=headers,
        )

    assert response.status_code == 200
    assert response.json()["content"].startswith("Subject:")


async def test_generate_email_draft_does_not_require_base_cv(client, db_session) -> None:
    # Unlike the CV/cover letter generators, an email draft doesn't need base CV text.
    token = await _register_and_get_token(client, "no-cv@example.com")
    headers = {"Authorization": f"Bearer {token}"}
    user_id = await _get_user_id(db_session, "no-cv@example.com")

    job = Job(
        external_id="job-no-cv",
        source=JobSource.ARBEITNOW,
        title="Werkstudent Backend Engineer",
        company="Acme GmbH",
        location="Berlin, Germany",
        remote=True,
        description="Python and SQL experience wanted.",
        url="https://example.com/job-no-cv",
    )
    db_session.add(job)
    await db_session.flush()
    application = Application(user_id=user_id, job_id=job.id, status=ApplicationStatus.FOUND)
    db_session.add(application)
    await db_session.commit()
    await db_session.refresh(application)

    with respx.mock:
        _mock_ollama("Subject: Application\n\nDear Hiring Team, ...")
        response = await client.post(
            "/documents/generate/email",
            json={"application_id": str(application.id)},
            headers=headers,
        )

    assert response.status_code == 200


async def test_save_document_creates_document_and_updates_application(client, db_session) -> None:
    token, application = await _setup_application_with_base_cv(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}

    response = await client.post(
        "/documents/save",
        json={
            "application_id": str(application.id),
            "type": "tailored_cv",
            "content": "Line one.\nLine two.",
            "language": "en",
        },
        headers=headers,
    )
    assert response.status_code == 201
    document_id = response.json()["id"]

    app_response = await client.get(f"/applications/{application.id}", headers=headers)
    assert app_response.json()["cv_document_id"] == document_id
    assert app_response.json()["status"] == "draft_ready"


async def test_download_document_pdf_and_docx(client, db_session) -> None:
    token, application = await _setup_application_with_base_cv(client, db_session)
    headers = {"Authorization": f"Bearer {token}"}

    save_response = await client.post(
        "/documents/save",
        json={
            "application_id": str(application.id),
            "type": "cover_letter",
            "content": "Dear hiring manager,\nI am interested in this role.",
            "language": "en",
        },
        headers=headers,
    )
    document_id = save_response.json()["id"]

    pdf_response = await client.get(
        f"/documents/{document_id}/download", params={"format": "pdf"}, headers=headers
    )
    assert pdf_response.status_code == 200
    assert pdf_response.content.startswith(b"%PDF")

    docx_response = await client.get(
        f"/documents/{document_id}/download", params={"format": "docx"}, headers=headers
    )
    assert docx_response.status_code == 200
    assert docx_response.content.startswith(b"PK")


async def test_download_document_requires_ownership(client, db_session) -> None:
    token, application = await _setup_application_with_base_cv(
        client, db_session, "owner@example.com"
    )
    headers = {"Authorization": f"Bearer {token}"}
    save_response = await client.post(
        "/documents/save",
        json={
            "application_id": str(application.id),
            "type": "tailored_cv",
            "content": "Some content.",
            "language": "en",
        },
        headers=headers,
    )
    document_id = save_response.json()["id"]

    other_token = await _register_and_get_token(client, "intruder@example.com")
    other_headers = {"Authorization": f"Bearer {other_token}"}
    response = await client.get(
        f"/documents/{document_id}/download", params={"format": "pdf"}, headers=other_headers
    )
    assert response.status_code == 404


async def test_documents_require_auth(client) -> None:
    response = await client.post(
        "/documents/generate/cv", json={"application_id": str(uuid.uuid4())}
    )
    assert response.status_code == 401


async def test_download_document_with_non_latin1_company_name(client, db_session) -> None:
    # Regression test: HTTP header values must be Latin-1/ASCII-safe, but job/company
    # names (sourced from external job boards) can contain arbitrary unicode — this
    # previously crashed the download endpoint with a raw UnicodeEncodeError.
    token, application = await _setup_application_with_base_cv(
        client, db_session, "unicode@example.com", company="1KOMMA5˚"
    )
    headers = {"Authorization": f"Bearer {token}"}
    save_response = await client.post(
        "/documents/save",
        json={
            "application_id": str(application.id),
            "type": "tailored_cv",
            "content": "Some content.",
            "language": "en",
        },
        headers=headers,
    )
    assert save_response.status_code == 201
    document_id = save_response.json()["id"]

    response = await client.get(
        f"/documents/{document_id}/download", params={"format": "pdf"}, headers=headers
    )
    assert response.status_code == 200
    assert response.content.startswith(b"%PDF")

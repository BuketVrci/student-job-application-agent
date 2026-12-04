import io


async def _register_and_get_token(client, email: str = "profile@example.com") -> str:
    await client.post(
        "/auth/register",
        json={"email": email, "password": "supersecret123", "full_name": "Profile Tester"},
    )
    login = await client.post("/auth/login", json={"email": email, "password": "supersecret123"})
    return login.json()["access_token"]


def _build_minimal_docx(lines: list[str]) -> bytes:
    from docx import Document

    buffer = io.BytesIO()
    document = Document()
    for line in lines:
        document.add_paragraph(line)
    document.save(buffer)
    return buffer.getvalue()


async def test_get_profile_defaults(client) -> None:
    token = await _register_and_get_token(client)
    response = await client.get("/profile/me", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200
    body = response.json()
    assert body["field_of_study"] is None
    assert body["target_role_type"] == "either"
    assert body["remote_ok"] is True


async def test_update_profile(client) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    response = await client.put(
        "/profile/me",
        headers=headers,
        json={
            "field_of_study": "Computer Science",
            "target_role_type": "werkstudent",
            "preferred_cities": ["Berlin", "Munich"],
            "skills": ["Python", "SQL"],
        },
    )
    assert response.status_code == 200
    body = response.json()
    assert body["field_of_study"] == "Computer Science"
    assert body["preferred_cities"] == ["Berlin", "Munich"]


async def test_upload_cv_extracts_text_and_links_profile(client) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}

    docx_bytes = _build_minimal_docx(["Ada Lovelace", "Python, SQL, Leadership"])
    response = await client.post(
        "/profile/me/cv",
        headers=headers,
        files={
            "file": (
                "cv.docx",
                docx_bytes,
                "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
        },
    )
    assert response.status_code == 201
    assert response.json()["base_cv_document_id"] is not None


async def test_upload_cv_rejects_unsupported_type(client) -> None:
    token = await _register_and_get_token(client)
    headers = {"Authorization": f"Bearer {token}"}
    response = await client.post(
        "/profile/me/cv",
        headers=headers,
        files={"file": ("cv.txt", b"plain text resume", "text/plain")},
    )
    assert response.status_code == 400

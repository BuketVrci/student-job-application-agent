async def test_register_and_login(client) -> None:
    register_response = await client.post(
        "/auth/register",
        json={
            "email": "ada@example.com",
            "password": "supersecret123",
            "full_name": "Ada Lovelace",
        },
    )
    assert register_response.status_code == 201
    body = register_response.json()
    assert body["email"] == "ada@example.com"
    assert "hashed_password" not in body

    login_response = await client.post(
        "/auth/login", json={"email": "ada@example.com", "password": "supersecret123"}
    )
    assert login_response.status_code == 200
    token = login_response.json()["access_token"]

    me_response = await client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_response.status_code == 200
    assert me_response.json()["email"] == "ada@example.com"


async def test_register_duplicate_email_rejected(client) -> None:
    payload = {"email": "dup@example.com", "password": "supersecret123", "full_name": "Dup User"}
    first = await client.post("/auth/register", json=payload)
    assert first.status_code == 201
    second = await client.post("/auth/register", json=payload)
    assert second.status_code == 400


async def test_login_wrong_password_rejected(client) -> None:
    await client.post(
        "/auth/register",
        json={"email": "bob@example.com", "password": "correctpass1", "full_name": "Bob"},
    )
    response = await client.post(
        "/auth/login", json={"email": "bob@example.com", "password": "wrongpass"}
    )
    assert response.status_code == 401


async def test_me_requires_auth(client) -> None:
    response = await client.get("/auth/me")
    assert response.status_code == 401

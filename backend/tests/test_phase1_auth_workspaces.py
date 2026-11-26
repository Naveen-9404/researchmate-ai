import uuid
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient

from app.main import app


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_check(async_client: AsyncClient):
    response = await async_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["app"] == "ResearchMate AI"


@pytest.mark.asyncio
async def test_user_registration_login_and_me(async_client: AsyncClient):
    unique_suffix = uuid.uuid4().hex[:8]
    email = f"researcher_{unique_suffix}@example.com"
    password = "SecurePassword123!"
    full_name = "Dr. Jane Doe"

    # 1. Register new user
    reg_payload = {
        "email": email,
        "password": password,
        "full_name": full_name,
    }
    reg_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert "access_token" in reg_data
    assert reg_data["token_type"] == "bearer"
    assert reg_data["user"]["email"] == email
    assert reg_data["user"]["full_name"] == full_name

    token = reg_data["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Reject duplicate registration
    dup_res = await async_client.post("/api/v1/auth/register", json=reg_payload)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"].lower()

    # 3. Login with valid credentials
    login_res = await async_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": password},
    )
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert "access_token" in login_data
    assert login_data["user"]["email"] == email

    # 4. Login with invalid password
    bad_login_res = await async_client.post(
        "/api/v1/auth/login",
        json={"email": email, "password": "WrongPassword!"},
    )
    assert bad_login_res.status_code == 401

    # 5. Access /me endpoint
    me_res = await async_client.get("/api/v1/auth/me", headers=headers)
    assert me_res.status_code == 200
    me_data = me_res.json()
    assert me_data["email"] == email
    assert me_data["full_name"] == full_name


@pytest.mark.asyncio
async def test_unauthorized_workspace_access(async_client: AsyncClient):
    # Attempt to list workspaces without token
    res = await async_client.get("/api/v1/workspaces/")
    assert res.status_code in (401, 403)

    # Attempt with malformed token
    bad_headers = {"Authorization": "Bearer invalid.jwt.token"}
    bad_res = await async_client.get("/api/v1/workspaces/", headers=bad_headers)
    assert bad_res.status_code == 401


@pytest.mark.asyncio
async def test_workspace_crud_lifecycle(async_client: AsyncClient):
    suffix = uuid.uuid4().hex[:8]
    email = f"ws_user_{suffix}@example.com"
    reg_res = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "Password123!",
            "full_name": "Workspace Tester",
        },
    )
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Create workspace
    create_payload = {
        "name": "Quantum Computing 2026",
        "domain": "Physics / Computer Science",
        "description": "Exploration of fault-tolerant quantum algorithms",
    }
    create_res = await async_client.post(
        "/api/v1/workspaces/", json=create_payload, headers=headers
    )
    assert create_res.status_code == 201
    ws_data = create_res.json()
    ws_id = ws_data["id"]
    assert ws_data["name"] == create_payload["name"]
    assert ws_data["domain"] == create_payload["domain"]
    assert ws_data["description"] == create_payload["description"]

    # 2. List workspaces
    list_res = await async_client.get("/api/v1/workspaces/", headers=headers)
    assert list_res.status_code == 200
    workspaces = list_res.json()
    assert any(w["id"] == ws_id for w in workspaces)

    # 3. Get single workspace
    get_res = await async_client.get(
        f"/api/v1/workspaces/{ws_id}", headers=headers
    )
    assert get_res.status_code == 200
    assert get_res.json()["id"] == ws_id

    # 4. Delete workspace
    del_res = await async_client.delete(
        f"/api/v1/workspaces/{ws_id}", headers=headers
    )
    assert del_res.status_code == 200

    # 5. Verify deleted workspace returns 404
    get_after_del = await async_client.get(
        f"/api/v1/workspaces/{ws_id}", headers=headers
    )
    assert get_after_del.status_code == 404


@pytest.mark.asyncio
async def test_workspace_user_isolation(async_client: AsyncClient):
    # User A setup
    user_a_email = f"user_a_{uuid.uuid4().hex[:8]}@example.com"
    res_a = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": user_a_email,
            "password": "PasswordA123!",
            "full_name": "User Alpha",
        },
    )
    headers_a = {"Authorization": f"Bearer {res_a.json()['access_token']}"}

    # User B setup
    user_b_email = f"user_b_{uuid.uuid4().hex[:8]}@example.com"
    res_b = await async_client.post(
        "/api/v1/auth/register",
        json={
            "email": user_b_email,
            "password": "PasswordB123!",
            "full_name": "User Beta",
        },
    )
    headers_b = {"Authorization": f"Bearer {res_b.json()['access_token']}"}

    # User A creates a private workspace
    ws_res = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Alpha Confidential Research"},
        headers=headers_a,
    )
    assert ws_res.status_code == 201
    ws_id = ws_res.json()["id"]

    # User B cannot view User A's workspace
    b_view_res = await async_client.get(
        f"/api/v1/workspaces/{ws_id}", headers=headers_b
    )
    assert b_view_res.status_code == 404

    # User B cannot delete User A's workspace
    b_delete_res = await async_client.delete(
        f"/api/v1/workspaces/{ws_id}", headers=headers_b
    )
    assert b_delete_res.status_code == 404

    # User B's workspace list does NOT include User A's workspace
    b_list_res = await async_client.get("/api/v1/workspaces/", headers=headers_b)
    assert b_list_res.status_code == 200
    assert not any(w["id"] == ws_id for w in b_list_res.json())

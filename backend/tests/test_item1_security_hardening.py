import uuid
import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from unittest.mock import AsyncMock

from app.core.config import Settings, settings
from app.core.database import get_db
from app.core.rate_limiter import is_rate_limiting_enabled, limiter
from app.main import app


@pytest_asyncio.fixture
async def async_client():
    async with AsyncClient(
        transport=ASGITransport(app=app), base_url="http://test"
    ) as ac:
        yield ac


@pytest.mark.asyncio
async def test_health_check_healthy(async_client: AsyncClient):
    """Verify /health returns 200 and reports database: connected when DB is operational."""
    response = await async_client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert data["app"] == settings.APP_NAME
    assert data["database"] == "connected"
    assert "environment" in data


@pytest.mark.asyncio
async def test_health_check_database_disconnected(async_client: AsyncClient):
    """Verify /health returns HTTP 503 and unhealthy status when database query fails."""
    mock_db = AsyncMock(spec=AsyncSession)
    mock_db.execute.side_effect = RuntimeError("Database connection timed out")

    async def override_get_db():
        yield mock_db

    app.dependency_overrides[get_db] = override_get_db
    try:
        response = await async_client.get("/health")
        assert response.status_code == 503
        data = response.json()
        detail = data.get("detail", {})
        assert detail.get("status") == "unhealthy"
        assert detail.get("database") == "disconnected"
        assert "Database connection timed out" in detail.get("error", "")
    finally:
        app.dependency_overrides.pop(get_db, None)


@pytest.mark.asyncio
async def test_upload_rejects_missing_pdf_magic_bytes(async_client: AsyncClient):
    """Verify PDF upload rejects files without '%PDF-' header even with .pdf extension."""
    # 1. Register user & create workspace
    email = f"sec_test_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Sec Tester"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ws = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Security Test Lab"},
        headers=headers,
    )
    ws_id = ws.json()["id"]

    # 2. Attempt to upload a spoofed file with fake extension and mime type but invalid bytes
    fake_pdf_bytes = b"This is plain text pretending to be a PDF file."
    res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/upload",
        files={"file": ("malicious.pdf", fake_pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert res.status_code == 400
    assert "missing %PDF- magic header" in res.json()["detail"]


@pytest.mark.asyncio
async def test_upload_rejects_empty_file(async_client: AsyncClient):
    """Verify PDF upload rejects zero-byte empty files."""
    email = f"sec_empty_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Empty Tester"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ws = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Empty Lab"},
        headers=headers,
    )
    ws_id = ws.json()["id"]

    res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/upload",
        files={"file": ("empty.pdf", b"", "application/pdf")},
        headers=headers,
    )
    assert res.status_code == 400
    assert "Uploaded file is empty" in res.json()["detail"]


@pytest.mark.asyncio
async def test_upload_rejects_oversized_file(async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch):
    """Verify PDF upload rejects files exceeding MAX_UPLOAD_SIZE_BYTES with HTTP 413."""
    email = f"sec_size_{uuid.uuid4().hex[:8]}@example.com"
    reg = await async_client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "Password123!", "full_name": "Size Tester"},
    )
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    ws = await async_client.post(
        "/api/v1/workspaces/",
        json={"name": "Size Lab"},
        headers=headers,
    )
    ws_id = ws.json()["id"]

    # Temporarily set max upload size to 64 bytes
    monkeypatch.setattr(settings, "MAX_UPLOAD_SIZE_BYTES", 64)

    # 128 bytes file starting with %PDF-
    large_pdf_bytes = b"%PDF-1.4 " + (b"A" * 120)
    res = await async_client.post(
        f"/api/v1/workspaces/{ws_id}/papers/upload",
        files={"file": ("large.pdf", large_pdf_bytes, "application/pdf")},
        headers=headers,
    )
    assert res.status_code == 413
    assert "File exceeds maximum allowed upload size" in res.json()["detail"]


def test_cors_origins_parsing():
    """Verify settings.cors_origins_list properly parses lists, comma-separated strings, and JSON lists."""
    s1 = Settings(CORS_ORIGINS=["http://localhost:5173", " https://app.researchmate.ai "])
    assert s1.cors_origins_list == ["http://localhost:5173", "https://app.researchmate.ai"]

    s2 = Settings(CORS_ORIGINS="http://localhost:5173, https://custom.domain.com , http://127.0.0.1:3000")
    assert s2.cors_origins_list == [
        "http://localhost:5173",
        "https://custom.domain.com",
        "http://127.0.0.1:3000",
    ]

    # JSON list string parsing
    s3 = Settings(CORS_ORIGINS='["http://localhost:5173", "http://127.0.0.1:5173"]')
    assert s3.cors_origins_list == ["http://localhost:5173", "http://127.0.0.1:5173"]

    # Empty / fallback defaults
    s4 = Settings(CORS_ORIGINS="")
    assert "http://localhost:5173" in s4.cors_origins_list
    assert "http://127.0.0.1:5173" in s4.cors_origins_list
    assert "http://localhost:3000" in s4.cors_origins_list
    assert "http://127.0.0.1:3000" in s4.cors_origins_list


def test_database_url_normalization_for_render():
    """Verify DATABASE_URL normalizes postgres://, postgresql://, and sslmode=require for asyncpg."""
    # Render default format: postgres://
    s1 = Settings(DATABASE_URL="postgres://user:pass@ep-host.render.com:5432/db")
    assert s1.DATABASE_URL == "postgresql+asyncpg://user:pass@ep-host.render.com:5432/db"

    # Standard PostgreSQL prefix: postgresql://
    s2 = Settings(DATABASE_URL="postgresql://user:pass@ep-host.render.com:5432/db")
    assert s2.DATABASE_URL == "postgresql+asyncpg://user:pass@ep-host.render.com:5432/db"

    # With sslmode=require (unsupported directly by asyncpg)
    s3 = Settings(DATABASE_URL="postgres://user:pass@ep-host.render.com:5432/db?sslmode=require")
    assert s3.DATABASE_URL == "postgresql+asyncpg://user:pass@ep-host.render.com:5432/db?ssl=require"

    # Already normalized
    s4 = Settings(DATABASE_URL="postgresql+asyncpg://user:pass@127.0.0.1:5432/db")
    assert s4.DATABASE_URL == "postgresql+asyncpg://user:pass@127.0.0.1:5432/db"


@pytest.mark.asyncio
async def test_cors_middleware_headers(async_client: AsyncClient):
    """Verify CORS headers are returned for allowed origins and omitted for disallowed origins."""
    allowed_origin = "http://localhost:5173"
    res_allowed = await async_client.options(
        "/health",
        headers={
            "Origin": allowed_origin,
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res_allowed.headers.get("access-control-allow-origin") == allowed_origin

    disallowed_origin = "http://malicious-site.com"
    res_disallowed = await async_client.options(
        "/health",
        headers={
            "Origin": disallowed_origin,
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res_disallowed.headers.get("access-control-allow-origin") != disallowed_origin


@pytest.mark.asyncio
async def test_cors_headers_on_auth_endpoints_and_errors(async_client: AsyncClient):
    """Verify CORS headers are returned on auth endpoints and on error responses for allowed origins."""
    origin = "http://localhost:5173"

    # 1. Preflight on /api/v1/auth/login
    res_preflight = await async_client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": origin,
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type",
        },
    )
    assert res_preflight.headers.get("access-control-allow-origin") == origin

    # 2. 401 on /api/v1/auth/me (unauthenticated error response includes CORS headers)
    res_me = await async_client.get(
        "/api/v1/auth/me",
        headers={"Origin": origin},
    )
    assert res_me.status_code in (401, 403)
    assert res_me.headers.get("access-control-allow-origin") == origin

    # 3. 401 on /api/v1/auth/login (invalid credentials error response includes CORS headers)
    res_login = await async_client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "WrongPassword!"},
        headers={"Origin": origin},
    )
    assert res_login.status_code == 401
    assert res_login.headers.get("access-control-allow-origin") == origin


def test_jwt_secret_validation_in_production():
    """Verify production settings disallow weak, default, or missing JWT secret keys."""
    # Production with default dev secret should fail
    with pytest.raises(ValueError, match="JWT_SECRET_KEY must be explicitly set"):
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="dev-secret-key-change-in-production-32chars",
        )

    # Production with short secret (< 32 chars) should fail
    with pytest.raises(ValueError, match="JWT_SECRET_KEY must be explicitly set"):
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="too-short-secret",
        )

    # Production with empty/None secret should fail
    with pytest.raises(ValueError, match="JWT_SECRET_KEY must be explicitly set"):
        Settings(
            APP_ENV="production",
            JWT_SECRET_KEY="",
        )

    # Production with strong 32+ char secret should succeed
    strong_secret = "a_very_secure_and_long_production_secret_key_12345"
    s_prod = Settings(
        APP_ENV="production",
        JWT_SECRET_KEY=strong_secret,
    )
    assert s_prod.JWT_SECRET_KEY == strong_secret

    # Development mode without secret generates safe random fallback
    s_dev = Settings(APP_ENV="development", JWT_SECRET_KEY="")
    assert s_dev.JWT_SECRET_KEY is not None
    assert len(s_dev.JWT_SECRET_KEY) >= 32


def test_rate_limiter_defaults_and_wiring():
    """Verify rate limiter is wired and limits are properly defined."""
    assert settings.RATE_LIMIT_ENABLED is True
    assert settings.RATE_LIMIT_DEFAULT == "120/minute"
    assert settings.RATE_LIMIT_AUTH == "20/minute"
    assert settings.RATE_LIMIT_UPLOAD == "15/minute"
    assert settings.RATE_LIMIT_RAG == "30/minute"
    assert limiter is not None
    assert app.state.limiter is limiter


@pytest.mark.asyncio
async def test_rate_limiter_enforcement_when_active(async_client: AsyncClient):
    """Verify rate limiter triggers HTTP 429 when requests exceed endpoint rate limit."""
    from fastapi import Request
    from fastapi.responses import JSONResponse

    limiter.enabled = True

    @app.get("/rate-limit-check-endpoint")
    @limiter.limit("2/minute")
    async def temp_limited_endpoint(request: Request):
        return JSONResponse(content={"ok": True})

    try:
        r1 = await async_client.get("/rate-limit-check-endpoint")
        assert r1.status_code == 200

        r2 = await async_client.get("/rate-limit-check-endpoint")
        assert r2.status_code == 200

        r3 = await async_client.get("/rate-limit-check-endpoint")
        assert r3.status_code == 429
        assert "Too Many Requests" in r3.text or "Rate limit exceeded" in r3.text
    finally:
        limiter.enabled = None


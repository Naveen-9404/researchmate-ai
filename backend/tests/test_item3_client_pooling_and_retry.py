import asyncio
import pytest
from unittest.mock import AsyncMock, MagicMock, patch
import httpx
from openai import RateLimitError

from app.core.http_client import (
    close_shared_clients,
    fetch_with_retry,
    get_shared_httpx_client,
    get_shared_openai_client,
    retry_with_backoff,
)


@pytest.mark.asyncio
async def test_shared_httpx_client_pooling_and_cleanup():
    """Verify shared httpx client returns a singleton with pooling limits and cleans up cleanly."""
    c1 = get_shared_httpx_client()
    c2 = get_shared_httpx_client()
    assert c1 is c2, "get_shared_httpx_client must return the singleton instance"
    assert not c1.is_closed

    # Verify connection pooling configuration
    pool = getattr(c1._transport, "_pool", None)
    if pool is not None:
        assert getattr(pool, "_max_keepalive_connections", None) == 20
        assert getattr(pool, "_max_connections", None) == 50

    await close_shared_clients()
    assert c1.is_closed, "Client must be closed after close_shared_clients()"

    # Re-acquisition creates a new active singleton
    c3 = get_shared_httpx_client()
    assert not c3.is_closed
    assert c3 is not c1
    await close_shared_clients()


@pytest.mark.asyncio
async def test_retry_with_backoff_success_after_transient_failure():
    """Verify retry_with_backoff retries on transient exceptions and succeeds."""
    attempts = 0

    async def flaky_call():
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            raise httpx.ConnectError("Transient connection refused")
        return "success"

    result = await retry_with_backoff(
        flaky_call,
        max_retries=3,
        initial_delay=0.01,
        max_delay=0.05,
        jitter=0.01,
        operation_name="flaky_call",
    )
    assert result == "success"
    assert attempts == 3


@pytest.mark.asyncio
async def test_retry_with_backoff_exhausts_retries():
    """Verify retry_with_backoff raises the exception once max_retries are reached."""
    attempts = 0

    async def failing_call():
        nonlocal attempts
        attempts += 1
        raise httpx.ReadTimeout("Socket read timed out")

    with pytest.raises(httpx.ReadTimeout):
        await retry_with_backoff(
            failing_call,
            max_retries=2,
            initial_delay=0.01,
            max_delay=0.02,
            jitter=0.005,
            operation_name="failing_call",
        )
    assert attempts == 3  # initial + 2 retries


@pytest.mark.asyncio
async def test_retry_with_backoff_raises_non_transient_immediately():
    """Verify retry_with_backoff does not retry on non-transient exceptions like ValueError."""
    attempts = 0

    async def bad_param_call():
        nonlocal attempts
        attempts += 1
        raise ValueError("Invalid argument")

    with pytest.raises(ValueError, match="Invalid argument"):
        await retry_with_backoff(
            bad_param_call,
            max_retries=3,
            initial_delay=0.01,
            operation_name="bad_param",
        )
    assert attempts == 1, "Non-transient errors must fail immediately on attempt 1"


@pytest.mark.asyncio
async def test_fetch_with_retry_on_status_429_and_recovery():
    """Verify fetch_with_retry retries on HTTP 429 and returns 200 upon recovery."""
    client = MagicMock(spec=httpx.AsyncClient)
    attempts = 0

    res_429 = httpx.Response(429, request=httpx.Request("GET", "https://api.example.com"))
    res_200 = httpx.Response(200, json={"ok": True}, request=httpx.Request("GET", "https://api.example.com"))

    async def mock_request(*args, **kwargs):
        nonlocal attempts
        attempts += 1
        if attempts < 3:
            return res_429
        return res_200

    client.request = AsyncMock(side_effect=mock_request)
    client.get = AsyncMock(side_effect=mock_request)

    response = await fetch_with_retry(
        client,
        "https://api.example.com/papers",
        max_retries=3,
        initial_delay=0.01,
        max_delay=0.05,
        jitter=0.01,
    )
    assert response.status_code == 200
    assert attempts == 3


@pytest.mark.asyncio
async def test_fetch_with_retry_non_transient_status():
    """Verify fetch_with_retry returns 404 immediately without retrying."""
    client = MagicMock(spec=httpx.AsyncClient)
    res_404 = httpx.Response(404, request=httpx.Request("GET", "https://api.example.com"))
    client.request = AsyncMock(return_value=res_404)
    client.get = AsyncMock(return_value=res_404)

    response = await fetch_with_retry(
        client,
        "https://api.example.com/notfound",
        max_retries=3,
        initial_delay=0.01,
    )
    assert response.status_code == 404
    assert client.get.call_count == 1 or client.request.call_count == 1

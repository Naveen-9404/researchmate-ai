"""
Centralized HTTP and LLM client connection pooling and exponential backoff retry.
Provides:
- Shared singleton httpx.AsyncClient with connection pooling limits.
- Shared singleton AsyncOpenAI client reusing the underlying pooled HTTP client.
- Exponential backoff with randomized jitter on transient failures (429, 502, 503, 504, timeouts, network drops).
- Graceful shutdown / lifecycle cleanup hooks.
"""

import asyncio
import logging
import random
import re
from typing import Any, Callable, Coroutine, Optional, TypeVar
import httpx
from openai import (
    APIConnectionError,
    APITimeoutError,
    AsyncOpenAI,
    InternalServerError,
    RateLimitError,
)

from app.core.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T")

# Singleton pooled clients
_shared_httpx_client: Optional[httpx.AsyncClient] = None
_shared_openai_client: Optional[AsyncOpenAI] = None

TRANSIENT_HTTP_STATUS_CODES = {429, 502, 503, 504}
TRANSIENT_EXCEPTIONS = (
    httpx.TimeoutException,
    httpx.NetworkError,
    httpx.ConnectError,
    APITimeoutError,
    APIConnectionError,
    RateLimitError,
    InternalServerError,
)


def get_shared_httpx_client() -> httpx.AsyncClient:
    """
    Returns a shared, pooled httpx.AsyncClient instance.
    Uses connection limits and keepalive timeouts for high-concurrency efficiency.
    """
    global _shared_httpx_client
    if _shared_httpx_client is None or _shared_httpx_client.is_closed:
        max_keepalive = (
            40
            if getattr(settings, "PRESENTATION_MODE", False)
            else getattr(settings, "HTTPX_MAX_KEEPALIVE_CONNECTIONS", 20)
        )
        max_conn = (
            100
            if getattr(settings, "PRESENTATION_MODE", False)
            else getattr(settings, "HTTPX_MAX_CONNECTIONS", 50)
        )
        limits = httpx.Limits(
            max_keepalive_connections=max_keepalive,
            max_connections=max_conn,
            keepalive_expiry=60.0,
        )
        timeout = httpx.Timeout(20.0, connect=10.0)
        _shared_httpx_client = httpx.AsyncClient(limits=limits, timeout=timeout)
    return _shared_httpx_client


def get_shared_openai_client() -> AsyncOpenAI:
    """
    Returns a shared AsyncOpenAI client instance reusing the pooled HTTP connection.
    Raises ValueError if OPENAI_API_KEY is not configured so unit test mocks work cleanly.
    """
    global _shared_openai_client
    if not settings.OPENAI_API_KEY or not settings.OPENAI_API_KEY.strip():
        raise ValueError("OPENAI_API_KEY is not configured")

    base_url = (
        settings.OPENAI_BASE_URL.strip()
        if settings.OPENAI_BASE_URL and settings.OPENAI_BASE_URL.strip()
        else None
    )

    if _shared_openai_client is None:
        _shared_openai_client = AsyncOpenAI(
            api_key=settings.OPENAI_API_KEY,
            base_url=base_url,
            http_client=get_shared_httpx_client(),
        )
    return _shared_openai_client


async def close_shared_clients() -> None:
    """
    Gracefully cleans up and closes shared async clients during application shutdown.
    """
    global _shared_httpx_client, _shared_openai_client
    if _shared_openai_client is not None:
        try:
            await _shared_openai_client.close()
        except Exception as exc:
            logger.warning("Error closing shared OpenAI client: %s", exc)
        _shared_openai_client = None

    if _shared_httpx_client is not None and not _shared_httpx_client.is_closed:
        try:
            await _shared_httpx_client.aclose()
        except Exception as exc:
            logger.warning("Error closing shared HTTPX client: %s", exc)
        _shared_httpx_client = None


def _extract_retry_after(exc: Exception) -> Optional[float]:
    """
    Extracts Retry-After duration in seconds from:
    1. HTTP response headers on the exception (e.g. RateLimitError.response.headers)
    2. JSON body details (e.g. Google/Gemini quota failure details)
    3. Regex patterns in the error message string
    """
    # 1. Response headers
    exc_resp = getattr(exc, "response", None)
    if exc_resp is not None:
        headers = getattr(exc_resp, "headers", {}) or {}
        raw = headers.get("retry-after") or headers.get("Retry-After")
        if raw:
            try:
                return max(0.1, float(raw))
            except (ValueError, TypeError):
                pass

    # 2. Body details
    body = getattr(exc, "body", None)
    if isinstance(body, dict):
        err = body.get("error", {})
        if isinstance(err, dict):
            details = err.get("details", [])
            if isinstance(details, list):
                for item in details:
                    if isinstance(item, dict) and "retry_delay" in item:
                        try:
                            val = str(item["retry_delay"]).rstrip("s")
                            return max(0.1, float(val))
                        except (ValueError, TypeError):
                            pass

    # 3. String message regex
    msg = str(exc)
    match = re.search(r"retry\s*(?:after|in)?\s*[:\s]\s*(\d+(?:\.\d+)?)\s*s?", msg, re.IGNORECASE)
    if match:
        try:
            return max(0.1, float(match.group(1)))
        except (ValueError, TypeError):
            pass

    return None


async def retry_with_backoff(
    coro_fn: Callable[[], Coroutine[Any, Any, T]],
    max_retries: int = 3,
    initial_delay: float = 0.5,
    backoff_factor: float = 2.0,
    max_delay: float = 8.0,
    jitter: float = 0.25,
    operation_name: str = "operation",
) -> T:
    """
    Executes an async callable with exponential backoff and randomized jitter on transient failures.
    """
    attempt = 0
    while True:
        try:
            return await coro_fn()
        except Exception as exc:
            is_transient = isinstance(exc, TRANSIENT_EXCEPTIONS)
            if not is_transient or attempt >= max_retries:
                if attempt >= max_retries and is_transient:
                    logger.warning(
                        "Max retries (%d) exhausted for %s due to: %s",
                        max_retries,
                        operation_name,
                        exc,
                    )
                    if isinstance(exc, RateLimitError) or "429" in str(exc) or "quota" in str(exc).lower():
                        setattr(exc, "retry_after", _extract_retry_after(exc) or 15.0)
                raise

            retry_after_val = _extract_retry_after(exc)
            if retry_after_val is not None:
                delay = max(initial_delay, retry_after_val) + random.uniform(0.01, jitter)
            elif isinstance(exc, RateLimitError) or "429" in str(exc) or "quota" in str(exc).lower():
                delay = min(max_delay, max(initial_delay, initial_delay * (backoff_factor ** attempt))) + random.uniform(0.01, jitter)
            else:
                delay = min(max_delay, initial_delay * (backoff_factor ** attempt)) + random.uniform(0.01, jitter)

            logger.info(
                "Transient failure in %s (%s: %s). Retrying in %.2fs (attempt %d/%d)...",
                operation_name,
                exc.__class__.__name__,
                exc,
                delay,
                attempt + 1,
                max_retries,
            )
            await asyncio.sleep(delay)
            attempt += 1


async def fetch_with_retry(
    client: httpx.AsyncClient,
    url: str,
    method: str = "GET",
    max_retries: int = 3,
    initial_delay: float = 0.5,
    backoff_factor: float = 2.0,
    max_delay: float = 8.0,
    jitter: float = 0.25,
    **kwargs: Any,
) -> httpx.Response:
    """
    Performs an HTTP request with exponential backoff and jitter on transient HTTP status codes
    (429, 502, 503, 504) and transient network exceptions.
    Uses method-specific client call (e.g. client.get) to preserve mock/monkeypatch compatibility.
    """
    attempt = 0
    method_upper = method.upper()

    async def _do_request() -> httpx.Response:
        if method_upper == "GET" and hasattr(client, "get"):
            return await client.get(url, **kwargs)
        elif method_upper == "POST" and hasattr(client, "post"):
            return await client.post(url, **kwargs)
        elif method_upper == "PUT" and hasattr(client, "put"):
            return await client.put(url, **kwargs)
        elif method_upper == "DELETE" and hasattr(client, "delete"):
            return await client.delete(url, **kwargs)
        return await client.request(method, url, **kwargs)

    while True:
        try:
            resp = await _do_request()
            if resp.status_code in TRANSIENT_HTTP_STATUS_CODES and attempt < max_retries:
                retry_after_val = None
                raw_retry_after = resp.headers.get("retry-after") or resp.headers.get("Retry-After")
                if raw_retry_after:
                    try:
                        retry_after_val = float(raw_retry_after)
                    except (ValueError, TypeError):
                        pass

                if retry_after_val is not None:
                    delay = max(initial_delay, retry_after_val) + random.uniform(0.01, jitter)
                else:
                    delay = min(max_delay, initial_delay * (backoff_factor ** attempt)) + random.uniform(0.01, jitter)

                logger.info(
                    "HTTP %d from %s. Retrying in %.2fs (attempt %d/%d)...",
                    resp.status_code,
                    url,
                    delay,
                    attempt + 1,
                    max_retries,
                )
                await asyncio.sleep(delay)
                attempt += 1
                continue
            return resp
        except (httpx.TimeoutException, httpx.NetworkError, httpx.ConnectError) as exc:
            if attempt >= max_retries:
                logger.warning("Max retries (%d) exhausted for %s due to %s", max_retries, url, exc)
                raise
            delay = min(max_delay, initial_delay * (backoff_factor ** attempt)) + random.uniform(0, jitter)
            logger.info(
                "Network error for %s (%s). Retrying in %.2fs (attempt %d/%d)...",
                url,
                exc.__class__.__name__,
                delay,
                attempt + 1,
                max_retries,
            )
            await asyncio.sleep(delay)
            attempt += 1

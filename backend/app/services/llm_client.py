import asyncio
import json
import logging
import re
import time
from typing import Any, Optional
from openai import NotFoundError

from app.core.config import settings
from app.core.http_client import get_shared_openai_client, retry_with_backoff

logger = logging.getLogger(__name__)

FALLBACK_CHAT_MODELS = ["gemini-3.5-flash", "gemini-3.1-flash-lite"]

_llm_semaphore: Optional[asyncio.Semaphore] = None


def get_llm_semaphore() -> asyncio.Semaphore:
    """
    Returns a lazy singleton asyncio.Semaphore bounding concurrent outbound LLM requests.
    Prevents burst traffic from 50-60 concurrent users from overwhelming upstream provider limits.
    """
    global _llm_semaphore
    if _llm_semaphore is None:
        concurrency = getattr(settings, "LLM_MAX_CONCURRENCY", 5) or 5
        _llm_semaphore = asyncio.Semaphore(concurrency)
    return _llm_semaphore


def _strip_markdown_json_fences(text: str) -> str:
    """Strips markdown ```json and ``` code block fences or preambles if present in LLM response."""
    cleaned = text.strip()
    if "```" in cleaned:
        match = re.search(r"```(?:json)?\s*([\s\S]*?)\s*```", cleaned)
        if match:
            candidate = match.group(1).strip()
            if candidate:
                return candidate

    if "{" in cleaned and "}" in cleaned:
        first_brace = cleaned.find("{")
        last_brace = cleaned.rfind("}")
        if 0 <= first_brace < last_brace:
            candidate = cleaned[first_brace : last_brace + 1].strip()
            try:
                json.loads(candidate)
                return candidate
            except Exception:
                pass

    return cleaned


async def generate_chat_completion(
    system_prompt: str,
    user_prompt: str,
    json_mode: bool = False,
    temperature: float = 0.2,
) -> dict[str, Any]:
    """
    Calls OpenAI-compatible Chat Completions using AsyncOpenAI.
    Compatible with OpenAI or Google Gemini (via OpenAI-compatible endpoint).
    Raises ValueError when OPENAI_API_KEY is not configured so tests can mock it cleanly.
    Supports graceful fallback if configured model is discontinued/not found (404).
    Returns content, token usage, and latency.
    """
    if not settings.OPENAI_API_KEY or not settings.OPENAI_API_KEY.strip():
        raise ValueError("OPENAI_API_KEY is not configured")

    client = get_shared_openai_client()
    model_to_use = settings.OPENAI_CHAT_MODEL or "gemini-3.5-flash"
    kwargs: dict[str, Any] = {
        "model": model_to_use,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        "temperature": temperature,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    start_time = time.perf_counter()
    response = None
    sem = get_llm_semaphore()
    async with sem:
        try:
            response = await retry_with_backoff(
                lambda: client.chat.completions.create(**kwargs),
                max_retries=4,
                initial_delay=1.0,
                backoff_factor=2.0,
                max_delay=20.0,
                jitter=0.5,
                operation_name=f"chat_completion({model_to_use})",
            )
        except NotFoundError as err:
            logger.warning(
                "Model '%s' returned 404 Not Found on completions endpoint: %s. Attempting fallback model...",
                model_to_use,
                err,
            )
            fallback_success = False
            for alt_model in FALLBACK_CHAT_MODELS:
                if alt_model == model_to_use:
                    continue
                try:
                    kwargs["model"] = alt_model
                    response = await retry_with_backoff(
                        lambda: client.chat.completions.create(**kwargs),
                        max_retries=3,
                        initial_delay=1.0,
                        backoff_factor=2.0,
                        max_delay=15.0,
                        jitter=0.5,
                        operation_name=f"chat_completion({alt_model})",
                    )
                    logger.info("Successfully recovered using fallback model '%s'", alt_model)
                    fallback_success = True
                    break
                except Exception as alt_err:
                    logger.warning("Fallback model '%s' also failed: %s", alt_model, alt_err)
            if not fallback_success:
                raise err

    latency_ms = (time.perf_counter() - start_time) * 1000

    choice = response.choices[0] if (response and response.choices) else None
    content = (choice.message.content or "") if choice else ""
    if json_mode and content:
        content = _strip_markdown_json_fences(content)

    prompt_tokens = response.usage.prompt_tokens if (response and response.usage) else 0
    completion_tokens = response.usage.completion_tokens if (response and response.usage) else 0
    total_tokens = response.usage.total_tokens if (response and response.usage) else 0

    return {
        "content": content,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "total_tokens": total_tokens,
        "latency_ms": latency_ms,
    }

from __future__ import annotations

import asyncio
import logging
from functools import lru_cache

import openai
from pydantic import ValidationError

from config import get_settings

from .models import RepoSummary

logger = logging.getLogger(__name__)

RESPONSE_FORMAT = {
    "type": "json_schema",
    "json_schema": {
        "name": "RepoSummary",
        "schema": RepoSummary.model_json_schema(),
    },
}

_LLM_TIMEOUT = 120.0
_RETRY_DELAY = 2.0
_RETRYABLE_ERRORS = (openai.APIConnectionError, openai.APITimeoutError, openai.InternalServerError)


@lru_cache(maxsize=1)
def _get_client() -> openai.AsyncOpenAI:
    settings = get_settings()
    return openai.AsyncOpenAI(
        base_url=settings.NEBIUS_API_BASE,
        api_key=settings.NEBIUS_API_KEY,
        timeout=_LLM_TIMEOUT,
    )


async def call_llm(system_prompt: str, user_prompt: str) -> RepoSummary:
    """Send a system + user prompt to the LLM and return a parsed RepoSummary."""
    settings = get_settings()
    client = _get_client()
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]

    last_error: Exception | None = None
    for attempt in range(2):
        try:
            response = await client.chat.completions.create(
                model=settings.MODEL_NAME,
                messages=messages,
                temperature=0.2,
                max_tokens=1024,
                response_format=RESPONSE_FORMAT,
            )
            break
        except _RETRYABLE_ERRORS as exc:
            last_error = exc
            if attempt == 0:
                logger.warning("LLM request failed (%s), retrying in %.0fs…", exc, _RETRY_DELAY)
                await asyncio.sleep(_RETRY_DELAY)
    else:
        raise last_error  # type: ignore[misc]

    raw_content = response.choices[0].message.content
    try:
        return RepoSummary.model_validate_json(raw_content)
    except ValidationError as exc:
        raise ValueError(f"LLM returned invalid JSON: {exc}") from exc

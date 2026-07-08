"""LiteLLM + Instructor client: provider-agnostic routing and structured outputs."""

from __future__ import annotations

import base64
import time
from functools import lru_cache
from pathlib import Path
from typing import TypeVar

import instructor
import litellm
from litellm import completion
from litellm.exceptions import AuthenticationError, RateLimitError as LiteLLMRateLimitError
from pydantic import BaseModel
from tenacity import (
    retry,
    retry_if_not_exception_type,
    stop_after_attempt,
    wait_exponential,
)

from ..config import get_settings
from ..utils.logging import get_logger
from . import token_usage

logger = get_logger(__name__)
settings = get_settings()

# Drop unsupported params per provider (temperature on some models, etc.).
litellm.drop_params = True

T = TypeVar("T", bound=BaseModel)

MAX_IMAGES_PER_CALL = 3


class ModelAuthError(RuntimeError):
    """Raised on 401/403 from the model endpoint. Not retried, not silently mocked."""


class RateLimitError(RuntimeError):
    """Raised on 429. Retried with backoff."""


@lru_cache
def _instructor_client():
    return instructor.from_litellm(completion)


def _encode_image(path: str | Path) -> str:
    p = Path(path)
    data = p.read_bytes()
    mime = "image/png" if p.suffix.lower() == ".png" else "image/jpeg"
    return f"data:{mime};base64,{base64.b64encode(data).decode()}"


def _litellm_kwargs(*, model: str | None = None, temperature: float | None = None) -> dict:
    """Build LiteLLM completion kwargs from app settings."""
    kwargs: dict = {
        "model": model or settings.model_name,
        "temperature": settings.model_temperature if temperature is None else temperature,
    }
    if settings.model_api_key:
        kwargs["api_key"] = settings.model_api_key
    if settings.model_base_url:
        kwargs["api_base"] = settings.model_base_url.rstrip("/")
    if settings.model_max_tokens > 0:
        kwargs["max_tokens"] = settings.model_max_tokens
    if settings.model_api_style == "azure" or (kwargs["model"] or "").startswith("azure/"):
        kwargs["api_version"] = settings.model_api_version
    for key, value in settings.extra_headers.items():
        kwargs.setdefault("extra_headers", {})[key] = value
    return kwargs


def _record_usage(raw_response, model: str | None) -> None:
    usage = getattr(raw_response, "usage", None)
    if not usage:
        return
    prompt_t = int(getattr(usage, "prompt_tokens", 0) or 0)
    completion_t = int(getattr(usage, "completion_tokens", 0) or 0)
    if isinstance(usage, dict):
        prompt_t = int(usage.get("prompt_tokens") or 0)
        completion_t = int(usage.get("completion_tokens") or 0)
    if prompt_t or completion_t:
        token_usage.record_usage(
            prompt_tokens=prompt_t,
            completion_tokens=completion_t,
            model=model,
            input_price_per_1m=settings.model_input_price_per_1m or None,
            output_price_per_1m=settings.model_output_price_per_1m or None,
        )


def _build_messages(
    system: str,
    user: str,
    image_paths: list[str] | None = None,
) -> list[dict]:
    messages: list[dict] = [{"role": "system", "content": system}]
    if image_paths:
        content: list[dict] = [{"type": "text", "text": user}]
        for img in image_paths[:MAX_IMAGES_PER_CALL]:
            if Path(img).exists():
                content.append(
                    {
                        "type": "image_url",
                        "image_url": {"url": _encode_image(img), "detail": "high"},
                    }
                )
        messages.append({"role": "user", "content": content})
    else:
        messages.append({"role": "user", "content": user})
    return messages


def _map_errors(exc: Exception) -> Exception:
    if isinstance(exc, AuthenticationError):
        return ModelAuthError(str(exc))
    if isinstance(exc, LiteLLMRateLimitError):
        return RateLimitError(str(exc))
    msg = str(exc).lower()
    if "authentication" in msg or "401" in msg or "403" in msg or "invalid api key" in msg:
        return ModelAuthError(str(exc))
    if "rate limit" in msg or "429" in msg:
        return RateLimitError(str(exc))
    return exc


@retry(
    stop=stop_after_attempt(4),
    wait=wait_exponential(min=2, max=30),
    retry=retry_if_not_exception_type(ModelAuthError),
    reraise=True,
)
def complete_with_tools(
    messages: list[dict],
    tools: list[dict],
    *,
    model: str | None = None,
    temperature: float | None = None,
):
    """One raw completion with function-calling enabled.

    Returns the assistant message object (may carry .tool_calls). The caller
    owns the agent loop: executing tools, appending results, and re-calling.
    """
    kwargs = _litellm_kwargs(model=model, temperature=temperature)
    kwargs["messages"] = messages
    kwargs["tools"] = tools
    try:
        response = completion(**kwargs)
    except Exception as exc:  # noqa: BLE001
        mapped = _map_errors(exc)
        if isinstance(mapped, RateLimitError):
            time.sleep(2)
        raise mapped from exc
    _record_usage(response, kwargs.get("model"))
    return response.choices[0].message


@retry(
    stop=stop_after_attempt(6),
    wait=wait_exponential(min=2, max=60),
    retry=retry_if_not_exception_type(ModelAuthError),
    reraise=True,
)
def complete_structured(
    response_model: type[T],
    system: str,
    user: str,
    *,
    model: str | None = None,
    temperature: float | None = None,
    image_paths: list[str] | None = None,
) -> T:
    """Call any LiteLLM-routed model and parse the response with Instructor."""
    kwargs = _litellm_kwargs(model=model, temperature=temperature)
    kwargs["messages"] = _build_messages(system, user, image_paths)
    client = _instructor_client()
    try:
        result, raw = client.chat.completions.create_with_completion(
            response_model=response_model,
            max_retries=2,
            **kwargs,
        )
    except Exception as exc:  # noqa: BLE001
        mapped = _map_errors(exc)
        if isinstance(mapped, RateLimitError):
            time.sleep(2)
        raise mapped from exc
    _record_usage(raw, kwargs.get("model"))
    return result

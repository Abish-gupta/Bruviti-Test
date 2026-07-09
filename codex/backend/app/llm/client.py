"""A thin async wrapper over the Anthropic Messages API.

This is the one seam the whole backend uses to reach an LLM. It hides how the
credential is presented (Bearer OAuth token vs. api key) and exposes four
intents:

    complete()        free text
    complete_json()   structured output via forced tool-use (validated JSON)
    describe_image()  vision (used for OCR of scanned pages)
    stream()          token-by-token text (used for streaming Q&A answers)

Swapping providers means reimplementing this class; nothing else changes.
"""

from __future__ import annotations

import asyncio
import base64
from functools import lru_cache
from typing import Any, AsyncIterator, Sequence

import anthropic

from app.config import Credential, get_settings, resolve_credential
from app.llm.models import ModelTier, model_for, model_for_tier


class LLMClient:
    """Async Anthropic client wired for either an api key or an OAuth token."""

    def __init__(self, credential: Credential | None = None) -> None:
        self._settings = get_settings()
        self._cred = credential or resolve_credential()
        headers = {"anthropic-version": self._settings.anthropic_version}
        if self._cred.is_oauth:
            headers["anthropic-beta"] = self._settings.oauth_beta_header
            self._client = anthropic.AsyncAnthropic(
                auth_token=self._cred.value,
                default_headers=headers,
                max_retries=self._settings.max_retries,
                timeout=self._settings.request_timeout_s,
                base_url=self._settings.api_base_url,
            )
        else:
            self._client = anthropic.AsyncAnthropic(
                api_key=self._cred.value,
                default_headers=headers,
                max_retries=self._settings.max_retries,
                timeout=self._settings.request_timeout_s,
                base_url=self._settings.api_base_url,
            )

    # ── free text ────────────────────────────────────────────────────────────
    async def complete(
        self,
        prompt: str,
        *,
        task: str = "qa",
        model: str | None = None,
        system: str | None = None,
        max_tokens: int = 2048,
        temperature: float = 0.3,
    ) -> str:
        resp = await self._create(
            model=model or model_for(task),
            system=system,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return _text_of(resp)

    # ── structured output (forced tool-use) ────────────────────────────────────
    async def complete_json(
        self,
        prompt: str,
        *,
        schema: dict[str, Any],
        tool_name: str = "emit",
        tool_description: str = "Return the result in the required structure.",
        task: str = "qa",
        model: str | None = None,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.2,
    ) -> dict[str, Any]:
        """Force the model to call one tool and return its validated input dict."""
        tool = {"name": tool_name, "description": tool_description, "input_schema": schema}
        resp = await self._create(
            model=model or model_for(task),
            system=system,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=temperature,
            tools=[tool],
            tool_choice={"type": "tool", "name": tool_name},
        )
        for block in resp.content:
            if block.type == "tool_use" and block.name == tool_name:
                return dict(block.input)
        raise LLMError(f"Model did not return a '{tool_name}' tool call.")

    # ── vision (OCR) ───────────────────────────────────────────────────────────
    async def describe_image(
        self,
        image: bytes,
        prompt: str,
        *,
        media_type: str = "image/png",
        task: str = "ocr",
        model: str | None = None,
        system: str | None = None,
        max_tokens: int = 4096,
        temperature: float = 0.0,
    ) -> str:
        content = [
            {
                "type": "image",
                "source": {
                    "type": "base64",
                    "media_type": media_type,
                    "data": base64.standard_b64encode(image).decode(),
                },
            },
            {"type": "text", "text": prompt},
        ]
        resp = await self._create(
            model=model or model_for(task),
            system=system,
            messages=[{"role": "user", "content": content}],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        return _text_of(resp)

    # ── streaming text ─────────────────────────────────────────────────────────
    async def stream(
        self,
        prompt: str,
        *,
        task: str = "qa",
        model: str | None = None,
        system: str | None = None,
        max_tokens: int = 2048,
        temperature: float = 0.3,
    ) -> AsyncIterator[str]:
        kwargs = _create_kwargs(
            model=model or model_for(task),
            system=system,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=max_tokens,
            temperature=temperature,
        )
        try:
            async for text in self._stream_once(kwargs):
                yield text
        except anthropic.RateLimitError:
            fast = model_for_tier(ModelTier.FAST)
            if kwargs["model"] == fast:
                raise LLMError("Rate limited (fast model). Please retry shortly.")
            kwargs["model"] = fast
            async for text in self._stream_once(kwargs):
                yield text

    async def _stream_once(self, kwargs: dict[str, Any]) -> AsyncIterator[str]:
        async with self._client.messages.stream(**kwargs) as stream:
            async for text in stream.text_stream:
                yield text

    # ── internals ──────────────────────────────────────────────────────────────
    async def _create(self, **kwargs: Any):
        """Create a message, falling back to the FAST model if the requested one
        is rate-limited. On this subscription plan sonnet/opus throttle hard, so
        a graceful downgrade keeps the app responsive instead of erroring."""
        fast = model_for_tier(ModelTier.FAST)
        try:
            return await self._client.messages.create(**_create_kwargs(**kwargs))
        except anthropic.RateLimitError:
            if kwargs.get("model") == fast:
                raise LLMError("Rate limited (fast model). Please retry shortly.")
            kwargs["model"] = fast
            try:
                return await self._client.messages.create(**_create_kwargs(**kwargs))
            except anthropic.APIStatusError as exc:
                raise LLMError(f"Anthropic API error {exc.status_code}: {exc.message}") from exc
        except anthropic.APIStatusError as exc:  # surface a clean error upward
            raise LLMError(f"Anthropic API error {exc.status_code}: {exc.message}") from exc

    async def aclose(self) -> None:
        await self._client.close()


class LLMError(RuntimeError):
    """Raised for unrecoverable LLM failures."""


def _create_kwargs(
    *,
    model: str,
    messages: Sequence[dict[str, Any]],
    max_tokens: int,
    temperature: float,
    system: str | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: dict[str, Any] | None = None,
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "model": model,
        "messages": list(messages),
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    if system:
        kwargs["system"] = system
    if tools:
        kwargs["tools"] = tools
    if tool_choice:
        kwargs["tool_choice"] = tool_choice
    return kwargs


def _text_of(resp: Any) -> str:
    return "".join(b.text for b in resp.content if getattr(b, "type", None) == "text").strip()


@lru_cache(maxsize=1)
def get_llm() -> LLMClient:
    """Process-wide singleton client."""
    return LLMClient()

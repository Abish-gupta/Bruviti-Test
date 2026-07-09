"""A fake LLM client for fast, deterministic generator tests.

Mirrors the ``LLMClient`` surface the generators use (``complete`` and
``complete_json``) and counts calls so tests can assert caching.
"""

from __future__ import annotations


class FakeLLM:
    def __init__(self, *, json_response: dict | None = None, text_response: str = "notes") -> None:
        self.json_response = json_response or {}
        self.text_response = text_response
        self.json_calls = 0
        self.text_calls = 0

    async def complete_json(self, prompt: str, **kwargs) -> dict:
        self.json_calls += 1
        return self.json_response

    async def complete(self, prompt: str, **kwargs) -> str:
        self.text_calls += 1
        return self.text_response

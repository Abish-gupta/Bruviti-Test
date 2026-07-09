"""Content-addressed caching for generated artifacts (Stretch Goal 6).

Keyed on the actual source content (plus task, model, and params), so identical
inputs — e.g. re-uploading the same PDF — reuse a stored artifact instead of
calling the model again. OCR is cached separately at the page level
(``ingestion/ocr.py``); this covers the higher-level generations.
"""

from __future__ import annotations

from typing import Awaitable, Callable

from app.llm.models import model_for
from app.storage import cache


async def cached(task: str, key_parts: tuple, producer: Callable[[], Awaitable[dict]]) -> dict:
    key = cache.content_key("gen", task, model_for(task), *key_parts)
    hit = cache.get(key)
    if hit is not None:
        return hit
    result = await producer()
    cache.put(key, result)
    return result

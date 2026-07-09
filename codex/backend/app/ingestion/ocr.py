"""Hybrid per-page text extraction.

For each page we take the cheaper, higher-fidelity source available:
- if the PDF already carries enough embedded text, use it verbatim;
- otherwise OCR the rendered page image with Claude vision (layout-aware,
  handles tables/diagrams in manuals far better than classic OCR).

Vision OCR is cached by (image bytes + model) so re-processing a document — or
re-uploading the same one — never pays for OCR twice.
"""

from __future__ import annotations

import asyncio
from dataclasses import dataclass

from app.config import get_settings
from app.ingestion.pdf import PageContent, is_scanned_page
from app.llm import LLMClient, model_for
from app.prompts import get_prompts
from app.storage import cache

_OCR_VERSION = "ocr_v1"  # bump to invalidate cached OCR


@dataclass(frozen=True)
class PageText:
    page: int
    text: str
    method: str  # "embedded" | "ocr"


async def extract_page(llm: LLMClient, page: PageContent) -> PageText:
    """Extract one page's text, preferring embedded text over OCR."""
    settings = get_settings()
    if not is_scanned_page(page.embedded_text, min_chars=settings.embedded_text_min_chars):
        return PageText(page=page.page, text=page.embedded_text, method="embedded")

    model = model_for("ocr")
    key = cache.content_key(page.image_png, _OCR_VERSION, model)
    cached = cache.get(key)
    if cached is not None:
        return PageText(page=page.page, text=cached, method="ocr")

    prompt = get_prompts().render("ocr_page", page_label=f"page {page.page}")
    text = await llm.describe_image(
        page.image_png, prompt.user, system=prompt.system, model=model
    )
    text = text.strip()
    cache.put(key, text)
    return PageText(page=page.page, text=text, method="ocr")


async def extract_document(
    llm: LLMClient,
    pages: list[PageContent],
    *,
    on_page=None,
) -> list[PageText]:
    """Extract all pages concurrently (bounded), preserving page order.

    ``on_page`` is an optional callback ``(done, total)`` for progress.
    """
    settings = get_settings()
    sem = asyncio.Semaphore(settings.ocr_concurrency)
    total = len(pages)
    done = 0
    results: list[PageText | None] = [None] * total

    async def worker(idx: int, page: PageContent) -> None:
        nonlocal done
        async with sem:
            results[idx] = await extract_page(llm, page)
        done += 1
        if on_page:
            on_page(done, total)

    await asyncio.gather(*(worker(i, p) for i, p in enumerate(pages)))
    return [r for r in results if r is not None]

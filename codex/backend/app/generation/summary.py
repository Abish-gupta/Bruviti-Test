"""Executive summary via map-reduce so it scales beyond one context window.

Map:  summarise each page-batch into compact notes (FAST model).
Reduce: synthesise the notes into a structured summary (BALANCED model).

For a small document there is one batch and one map call; for a long one the
map step fans out and the reduce still sees only distilled notes.
"""

from __future__ import annotations

import asyncio

from app.generation._cache import cached
from app.generation.context import batch_pages, load_pages
from app.generation.schemas import SUMMARY_SCHEMA
from app.llm import LLMClient
from app.prompts import get_prompts


async def _map_batch(llm: LLMClient, doc_name: str, section: str) -> str:
    prompt = get_prompts().render("summary_map", doc_name=doc_name, section=section)
    return await llm.complete(prompt.user, task="summary_map", system=prompt.system, max_tokens=1500)


async def generate_summary(llm: LLMClient, doc_id: str, doc_name: str) -> dict:
    pages = load_pages(doc_id)
    if not pages:
        raise ValueError(f"Document {doc_id} has no extracted text.")

    # Cache on the actual page text so identical content reuses the summary.
    fingerprint = "␟".join(p.get("text", "") for p in pages)

    async def produce() -> dict:
        batches = batch_pages(pages)
        notes_list = await asyncio.gather(*(_map_batch(llm, doc_name, b) for b in batches))
        notes = "\n\n".join(notes_list)
        prompt = get_prompts().render("summary_reduce", doc_name=doc_name, notes=notes)
        return await llm.complete_json(
            prompt.user,
            schema=SUMMARY_SCHEMA,
            tool_name="emit_summary",
            task="summary_reduce",
            system=prompt.system,
            max_tokens=3000,
        )

    return await cached("summary", (doc_name, fingerprint), produce)

"""Presentation outline generation: a titled deck of slides with bullets."""

from __future__ import annotations

from app.generation._cache import cached
from app.generation.schemas import SLIDES_SCHEMA
from app.llm import LLMClient
from app.prompts import get_prompts


async def generate_slides(llm: LLMClient, doc_name: str, content: str, *, n: int = 8) -> dict:
    async def produce() -> dict:
        prompt = get_prompts().render("slides", doc_name=doc_name, content=content, n=n)
        data = await llm.complete_json(
            prompt.user,
            schema=SLIDES_SCHEMA,
            tool_name="emit_slides",
            task="slides",
            system=prompt.system,
            max_tokens=3000,
        )
        slides = [
            {
                "title": str(s.get("title", "")).strip(),
                "bullets": [str(b).strip() for b in s.get("bullets", []) if str(b).strip()],
            }
            for s in data.get("slides", [])
            if str(s.get("title", "")).strip()
        ]
        return {"title": str(data.get("title", doc_name)).strip(), "slides": slides}

    return await cached("slides", (doc_name, content, n), produce)

"""Explain Like I'm… — the same material at beginner/intermediate/expert levels."""

from __future__ import annotations

from app.generation._cache import cached
from app.generation.schemas import ELI_SCHEMA
from app.llm import LLMClient
from app.prompts import get_prompts

LEVELS = ("beginner", "intermediate", "expert")


async def generate_eli(llm: LLMClient, doc_name: str, content: str) -> dict:
    async def produce() -> dict:
        prompt = get_prompts().render("eli", doc_name=doc_name, content=content)
        data = await llm.complete_json(
            prompt.user,
            schema=ELI_SCHEMA,
            tool_name="emit_eli",
            task="eli",
            system=prompt.system,
            max_tokens=3000,
        )
        return {level: str(data.get(level, "")).strip() for level in LEVELS}

    return await cached("eli", (doc_name, content), produce)

"""Two-host podcast script generation (NotebookLM-style).

Produces a titled list of speaker turns. The two host names are the single
source of truth here and are reused by the audio step to assign voices.
"""

from __future__ import annotations

from app.generation._cache import cached
from app.generation.schemas import SCRIPT_SCHEMA
from app.llm import LLMClient
from app.prompts import get_prompts

HOST_A = "Maya"
HOST_B = "Devin"


async def generate_script(
    llm: LLMClient,
    doc_name: str,
    content: str,
    *,
    target_turns: int = 20,
) -> dict:
    async def produce() -> dict:
        prompt = get_prompts().render(
            "script",
            doc_name=doc_name,
            content=content,
            host_a=HOST_A,
            host_b=HOST_B,
            target_turns=target_turns,
        )
        result = await llm.complete_json(
            prompt.user,
            schema=SCRIPT_SCHEMA,
            tool_name="emit_script",
            task="script",
            system=prompt.system,
            max_tokens=4096,
            temperature=0.6,
        )
        turns = [
            {"speaker": str(t.get("speaker", "")).strip(), "text": str(t.get("text", "")).strip()}
            for t in result.get("turns", [])
            if str(t.get("text", "")).strip()
        ]
        return {"title": str(result.get("title", doc_name)).strip(), "turns": turns, "hosts": [HOST_A, HOST_B]}

    return await cached("script", (doc_name, content, target_turns), produce)

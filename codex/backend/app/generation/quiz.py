"""Quiz generation: 10 understanding-focused MCQs as structured output.

Returns validated JSON (four options, a correct index, an explanation each).
Output is repaired defensively: options are clamped/padded to four and the
answer index kept in range, so a slightly off model response never crashes the
consumer.
"""

from __future__ import annotations

from app.generation._cache import cached
from app.generation.schemas import QUIZ_SCHEMA
from app.llm import LLMClient
from app.prompts import get_prompts


def _sanitize(questions: list[dict], n: int) -> list[dict]:
    clean: list[dict] = []
    for q in questions:
        options = [str(o) for o in q.get("options", []) if str(o).strip()]
        if len(options) < 2:
            continue
        options = options[:4]
        idx = int(q.get("answer_index", 0))
        idx = idx if 0 <= idx < len(options) else 0
        clean.append(
            {
                "question": str(q.get("question", "")).strip(),
                "options": options,
                "answer_index": idx,
                "explanation": str(q.get("explanation", "")).strip(),
            }
        )
    return clean[:n]


async def generate_quiz(llm: LLMClient, doc_name: str, content: str, *, n: int = 10) -> dict:
    async def produce() -> dict:
        prompt = get_prompts().render("quiz", doc_name=doc_name, content=content, n=n)
        result = await llm.complete_json(
            prompt.user,
            schema=QUIZ_SCHEMA,
            tool_name="emit_quiz",
            task="quiz",
            system=prompt.system,
            max_tokens=4096,
        )
        return {"questions": _sanitize(result.get("questions", []), n)}

    return await cached("quiz", (doc_name, content, n), produce)

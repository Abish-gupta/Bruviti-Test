"""Grounded question answering with citations and conflict detection.

Retrieves the most relevant chunks across one or more documents, shows them to
the model as numbered sources, and requires the answer to cite them with ``[n]``
markers — or to explicitly decline when the sources don't cover the question.

- ``answer`` is non-streaming and structured: it returns the prose answer, the
  cited sources, and any cross-document conflicts the model found.
- ``stream_answer`` yields the same answer token-by-token (for a responsive UI),
  emitting the sources up front and the citations at the end.

Multi-document Q&A needs no special path: retrieval spans every requested
document and each source carries its document name, so citations and conflicts
are attributed to the right document automatically.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import AsyncIterator

from app.config import get_settings
from app.generation.schemas import QA_ANSWER_SCHEMA
from app.llm import LLMClient
from app.prompts import get_prompts
from app.retrieval.retriever import RetrievedChunk, Retriever

NOT_FOUND = "I couldn't find an answer to this in the provided document(s)."
_CITE = re.compile(r"\[(\d+)\]")


@dataclass
class Source:
    n: int
    doc_id: str
    doc_name: str
    page: int
    pages: list[int]
    text: str
    score: float

    @property
    def page_label(self) -> str:
        return f"p.{self.pages[0]}" if len(self.pages) == 1 else f"pp.{self.pages[0]}–{self.pages[-1]}"

    def brief(self) -> dict:
        """Compact form for streaming events and conflict positions."""
        return {"n": self.n, "doc_name": self.doc_name, "page_label": self.page_label}


@dataclass
class QAResult:
    question: str
    answer: str
    grounded: bool
    cited: list[Source]                 # sources actually referenced in the answer
    retrieved: list[Source]             # everything shown to the model (transparency)
    conflicts: list[dict] = field(default_factory=list)  # cross-document disagreements


def _sources_from_hits(hits: list[RetrievedChunk]) -> list[Source]:
    return [
        Source(
            n=i + 1,
            doc_id=h.chunk.doc_id,
            doc_name=h.chunk.doc_name,
            page=h.chunk.page,
            pages=h.chunk.pages,
            text=h.chunk.text,
            score=h.score,
        )
        for i, h in enumerate(hits)
    ]


def build_prompt(question: str, sources: list[Source]):
    return get_prompts().render("qa_answer", question=question, sources=sources)


def retrieve_sources(question: str, doc_ids: list[str], *, top_k: int | None = None) -> list[Source]:
    top_k = top_k or get_settings().retrieval_top_k
    hits = Retriever.for_docs(doc_ids).search(question, top_k=top_k)
    return _sources_from_hits(hits)


def _grounded(answer: str) -> bool:
    return bool(answer) and NOT_FOUND.lower() not in answer.lower()


def _cited_sources(answer: str, sources: list[Source]) -> list[Source]:
    if not _grounded(answer):
        return []
    cited_ns = {int(n) for n in _CITE.findall(answer)}
    return [s for s in sources if s.n in cited_ns]


def _map_conflicts(raw: list, sources: list[Source]) -> list[dict]:
    """Attach document/page to each conflicting position via its source number."""
    by_n = {s.n: s for s in sources}
    mapped: list[dict] = []
    for conflict in raw or []:
        positions = []
        for pos in conflict.get("positions", []):
            src = by_n.get(int(pos.get("source", 0)))
            if src:
                positions.append({**src.brief(), "claim": str(pos.get("claim", "")).strip()})
        # A real conflict needs at least two sides, from different documents.
        docs = {p["doc_name"] for p in positions}
        if len(positions) >= 2 and len(docs) >= 2:
            mapped.append({"summary": str(conflict.get("summary", "")).strip(), "positions": positions})
    return mapped


def _finalize(question: str, data: dict, sources: list[Source]) -> QAResult:
    answer = str(data.get("answer", "")).strip()
    grounded = _grounded(answer) and bool(data.get("grounded", True))
    return QAResult(
        question=question,
        answer=answer,
        grounded=grounded,
        cited=_cited_sources(answer, sources),
        retrieved=sources,
        conflicts=_map_conflicts(data.get("conflicts", []), sources) if grounded else [],
    )


def _not_found_result(question: str) -> QAResult:
    return QAResult(question=question, answer=NOT_FOUND, grounded=False, cited=[], retrieved=[])


async def answer(llm: LLMClient, question: str, doc_ids: list[str], *, top_k: int | None = None) -> QAResult:
    sources = retrieve_sources(question, doc_ids, top_k=top_k)
    if not sources:
        return _not_found_result(question)
    prompt = build_prompt(question, sources)
    data = await llm.complete_json(
        prompt.user,
        schema=QA_ANSWER_SCHEMA,
        tool_name="emit_answer",
        task="qa",
        system=prompt.system,
        temperature=0.1,
    )
    return _finalize(question, data, sources)


async def stream_answer(
    llm: LLMClient, question: str, doc_ids: list[str], *, top_k: int | None = None
) -> AsyncIterator[dict]:
    """Yield streaming events: sources first, then answer tokens, then citations.

    Events: {"type": "sources", "sources": [...]}, {"type": "token", "text": ...},
    {"type": "done", "grounded": bool, "citations": [...]}.
    """
    sources = retrieve_sources(question, doc_ids, top_k=top_k)
    yield {"type": "sources", "sources": [s.brief() for s in sources]}

    if not sources:
        yield {"type": "token", "text": NOT_FOUND}
        yield {"type": "done", "grounded": False, "citations": []}
        return

    prompt = build_prompt(question, sources)
    parts: list[str] = []
    async for token in llm.stream(prompt.user, task="qa", system=prompt.system, temperature=0.1):
        parts.append(token)
        yield {"type": "token", "text": token}

    answer_text = "".join(parts).strip()
    cited = _cited_sources(answer_text, sources)
    yield {
        "type": "done",
        "grounded": _grounded(answer_text),
        "citations": [s.brief() for s in cited],
    }

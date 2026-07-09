"""Grounded question answering with citations.

Retrieves the most relevant chunks, shows them to the model as numbered
sources, and requires the answer to cite them with ``[n]`` markers — or to
explicitly decline when the sources don't cover the question. The same prompt
powers both the non-streaming ``answer`` and the streaming API path, so
behaviour is identical either way.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from app.config import get_settings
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


@dataclass
class QAResult:
    question: str
    answer: str
    grounded: bool
    cited: list[Source]      # sources actually referenced in the answer
    retrieved: list[Source]  # everything shown to the model (transparency)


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


def _finalize(question: str, answer: str, sources: list[Source]) -> QAResult:
    answer = answer.strip()
    grounded = bool(answer) and NOT_FOUND.lower() not in answer.lower()
    cited_ns = {int(n) for n in _CITE.findall(answer)} if grounded else set()
    cited = [s for s in sources if s.n in cited_ns]
    return QAResult(question=question, answer=answer, grounded=grounded, cited=cited, retrieved=sources)


def retrieve_sources(question: str, doc_ids: list[str], *, top_k: int | None = None) -> list[Source]:
    top_k = top_k or get_settings().retrieval_top_k
    hits = Retriever.for_docs(doc_ids).search(question, top_k=top_k)
    return _sources_from_hits(hits)


async def answer(llm: LLMClient, question: str, doc_ids: list[str], *, top_k: int | None = None) -> QAResult:
    sources = retrieve_sources(question, doc_ids, top_k=top_k)
    if not sources:
        return QAResult(question=question, answer=NOT_FOUND, grounded=False, cited=[], retrieved=[])
    prompt = build_prompt(question, sources)
    text = await llm.complete(prompt.user, task="qa", system=prompt.system, temperature=0.1)
    return _finalize(question, text, sources)

from __future__ import annotations

from dataclasses import asdict

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.generation.qa import Source, answer
from app.llm import get_llm

router = APIRouter(prefix="/api/qa", tags=["qa"])


class QARequest(BaseModel):
    question: str
    doc_ids: list[str]


def _source_payload(source: Source) -> dict:
    payload = asdict(source)
    payload["page_label"] = source.page_label
    return payload


@router.post("")
async def ask(request: QARequest) -> dict:
    if not request.doc_ids:
        raise HTTPException(status_code=400, detail="Select at least one document.")
    if not request.question.strip():
        raise HTTPException(status_code=400, detail="Question is required.")

    result = await answer(get_llm(), request.question, request.doc_ids)
    return {
        "question": result.question,
        "answer": result.answer,
        "grounded": result.grounded,
        "citations": [_source_payload(source) for source in result.cited],
        "retrieved": [_source_payload(source) for source in result.retrieved],
    }

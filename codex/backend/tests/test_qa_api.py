from dataclasses import asdict

from fastapi.testclient import TestClient

from app.generation.qa import QAResult, Source
from app.main import app


def _source() -> Source:
    return Source(
        n=1,
        doc_id="doc_1",
        doc_name="manual.pdf",
        page=5,
        pages=[5],
        text="Reset the ice maker by holding the switch.",
        score=0.25,
    )


def test_qa_returns_answer_and_citations(monkeypatch):
    async def fake_answer(llm, question, doc_ids):
        source = _source()
        return QAResult(
            question=question,
            answer="Hold the reset switch [1].",
            grounded=True,
            cited=[source],
            retrieved=[source],
        )

    monkeypatch.setattr("app.api.routes_qa.answer", fake_answer)
    monkeypatch.setattr("app.api.routes_qa.get_llm", lambda: object())

    with TestClient(app) as client:
        response = client.post("/api/qa", json={"question": "How do I reset it?", "doc_ids": ["doc_1"]})

    assert response.status_code == 200
    payload = response.json()
    assert payload["answer"] == "Hold the reset switch [1]."
    assert payload["grounded"] is True
    assert payload["citations"][0]["doc_name"] == "manual.pdf"
    assert payload["citations"][0]["page_label"] == "p.5"
    assert payload["retrieved"][0]["text"] == asdict(_source())["text"]


def test_qa_requires_document_selection():
    with TestClient(app) as client:
        response = client.post("/api/qa", json={"question": "Anything?", "doc_ids": []})

    assert response.status_code == 400

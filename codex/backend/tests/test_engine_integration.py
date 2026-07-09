"""End-to-end engine integration (offline).

Builds a small text PDF, runs the real ingestion pipeline (embedded-text path,
so no OCR/LLM call), then exercises real hybrid retrieval and the grounded-QA
assembly with a FakeLLM. This proves the modules connect end to end without any
network dependency.
"""

import fitz  # PyMuPDF
import pytest

from tests._fakes import FakeLLM

from app.generation import qa
from app.ingestion.pipeline import ingest_document
from app.retrieval.retriever import Retriever
from app.storage import db
from app.storage.files import DocWorkspace


def _make_text_pdf(path) -> None:
    doc = fitz.open()
    p1 = doc.new_page()
    p1.insert_text((72, 100), "Chapter One: Water Filter.\n\n"
                              "Prime the water filter for four minutes before first use to purge air.")
    p2 = doc.new_page()
    p2.insert_text((72, 100), "Chapter Two: Food Storage.\n\n"
                              "Store bread in the door bin and leafy greens in the crisper drawer.")
    doc.save(str(path))
    doc.close()


@pytest.mark.asyncio
async def test_ingest_retrieve_and_ground(tmp_path):
    db.init_db()
    doc_id = "itest_doc"
    ws = DocWorkspace(doc_id).ensure()
    _make_text_pdf(ws.source_pdf)
    db.create_document(doc_id, "handbook.pdf")

    # Ingestion uses the embedded-text path (no OCR/LLM).
    stats = await ingest_document(doc_id)
    assert stats["num_pages"] == 2
    assert stats["embedded_pages"] == 2
    assert stats["ocr_pages"] == 0
    assert stats["num_chunks"] >= 2
    assert db.get_document(doc_id)["status"] == "ready"

    # Real hybrid retrieval finds the right page.
    hits = Retriever.for_docs([doc_id]).search("how long to prime the water filter", top_k=3)
    assert hits
    assert hits[0].chunk.page == 1

    # Grounded QA assembly with a fake model that cites source [1].
    fake = FakeLLM(json_response={
        "answer": "Prime the filter for four minutes [1].",
        "grounded": True,
        "conflicts": [],
    })
    result = await qa.answer(fake, "How long should I prime the water filter?", [doc_id])
    assert result.grounded is True
    assert result.cited and result.cited[0].page == 1
    assert result.cited[0].doc_name == "handbook.pdf"


@pytest.mark.asyncio
async def test_unknown_question_declines(tmp_path):
    db.init_db()
    doc_id = "itest_doc2"
    ws = DocWorkspace(doc_id).ensure()
    _make_text_pdf(ws.source_pdf)
    db.create_document(doc_id, "handbook2.pdf")
    await ingest_document(doc_id)

    # Model honestly returns the not-found sentinel.
    fake = FakeLLM(json_response={"answer": qa.NOT_FOUND, "grounded": False, "conflicts": []})
    result = await qa.answer(fake, "What is the warranty period?", [doc_id])
    assert result.grounded is False
    assert result.cited == []

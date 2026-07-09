"""End-to-end ingestion: render → hybrid OCR → chunk → persist.

This is what a document's ``process`` job runs. It is deliberately linear and
reports progress through a callback so the job layer can stream status. Outputs
land in the document's workspace (``extract.json``, ``chunks.json``, page
images) and the document row is marked ``ready``.
"""

from __future__ import annotations

from typing import Callable

from app.config import get_settings
from app.ingestion.chunking import chunk_pages
from app.ingestion.ocr import extract_document
from app.ingestion.pdf import render_and_extract
from app.llm import get_llm
from app.storage import db
from app.storage.files import DocWorkspace

# progress callback: (fraction 0..1, message)
Progress = Callable[[float, str], None]


def _noop(fraction: float, message: str) -> None:  # pragma: no cover
    pass


async def ingest_document(doc_id: str, *, progress: Progress = _noop) -> dict:
    settings = get_settings()
    ws = DocWorkspace(doc_id).ensure()

    progress(0.02, "Rendering pages")
    pages = render_and_extract(
        ws.source_pdf,
        target_px=settings.ocr_target_px,
        min_dpi=settings.ocr_min_dpi,
        max_dpi=settings.ocr_max_dpi,
    )
    for page in pages:
        ws.page_image(page.page).write_bytes(page.image_png)

    progress(0.10, f"Extracting text from {len(pages)} pages")

    def on_page(done: int, total: int) -> None:
        progress(0.10 + 0.70 * done / total, f"Extracted {done}/{total} pages")

    page_texts = await extract_document(get_llm(), pages, on_page=on_page)

    progress(0.82, "Persisting extracted text")
    extract = [{"page": pt.page, "text": pt.text, "method": pt.method} for pt in page_texts]
    ws.write_json(ws.extract_path, extract)

    progress(0.88, "Chunking for retrieval")
    chunks = chunk_pages(
        doc_id,
        [{"page": e["page"], "text": e["text"]} for e in extract],
        target_tokens=settings.chunk_target_tokens,
        overlap_tokens=settings.chunk_overlap_tokens,
    )
    ws.write_json(
        ws.chunks_path,
        [{"index": c.index, "text": c.text, "pages": c.pages, "page": c.page} for c in chunks],
    )

    ocr_pages = sum(1 for e in extract if e["method"] == "ocr")
    stats = {
        "num_pages": len(pages),
        "ocr_pages": ocr_pages,
        "embedded_pages": len(pages) - ocr_pages,
        "num_chunks": len(chunks),
        "text_chars": sum(len(e["text"]) for e in extract),
    }
    db.update_document(doc_id, status="ready", num_pages=len(pages), error=None)
    progress(1.0, "Ready")
    return stats

from __future__ import annotations

from collections.abc import Awaitable, Callable

from app.ingestion.pipeline import ingest_document
from app.storage import db

Progress = Callable[[float, str], None]
Ingest = Callable[..., Awaitable[dict]]


async def run_process_job(job_id: str, *, ingest: Ingest = ingest_document) -> None:
    job = db.get_job(job_id)
    if job is None:
        raise KeyError(job_id)
    if job["doc_id"] is None:
        raise ValueError("Process job requires a document id.")

    db.update_document(job["doc_id"], status="processing", error=None)
    db.update_job(job_id, status="running", progress=0.0, message="Starting", error=None)

    def progress(fraction: float, message: str) -> None:
        db.update_job(job_id, progress=fraction, message=message)

    try:
        await ingest(job["doc_id"], progress=progress)
    except Exception as exc:
        db.update_document(job["doc_id"], status="failed", error=str(exc))
        db.update_job(job_id, status="failed", error=str(exc))
        return

    db.update_job(job_id, status="completed", progress=1.0, message="Completed", error=None)

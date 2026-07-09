from __future__ import annotations

import shutil
import uuid

from fastapi import APIRouter, BackgroundTasks, File, HTTPException, UploadFile

from app.jobs.manager import run_process_job
from app.storage import db
from app.storage.files import DocWorkspace

router = APIRouter(prefix="/api/documents", tags=["documents"])


@router.post("")
def upload_documents(files: list[UploadFile] = File(...)) -> dict:
    for upload in files:
        if not upload.filename or not upload.filename.lower().endswith(".pdf"):
            raise HTTPException(status_code=400, detail="Only PDF uploads are supported.")
        header = upload.file.read(5)
        upload.file.seek(0)
        if header != b"%PDF-":
            raise HTTPException(status_code=400, detail="Only valid PDF uploads are supported.")

    documents = []
    for upload in files:
        doc_id = f"doc_{uuid.uuid4().hex[:12]}"
        workspace = DocWorkspace(doc_id).ensure()
        with workspace.source_pdf.open("wb") as target:
            shutil.copyfileobj(upload.file, target)
        db.create_document(doc_id, upload.filename or "document.pdf")
        documents.append(db.get_document(doc_id))
    return {"documents": documents}


@router.get("")
def list_documents() -> dict:
    return {"documents": db.list_documents()}


@router.get("/{doc_id}")
def get_document(doc_id: str) -> dict:
    document = db.get_document(doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return {"document": document}


@router.post("/{doc_id}/process")
def process_document(doc_id: str, background_tasks: BackgroundTasks) -> dict:
    if db.get_document(doc_id) is None:
        raise HTTPException(status_code=404, detail="Document not found.")

    db.update_document(doc_id, status="processing", error=None)
    job_id = f"job_{uuid.uuid4().hex[:12]}"
    db.create_job(job_id, "process", doc_id)
    background_tasks.add_task(run_process_job, job_id)
    return {"job": db.get_job(job_id)}

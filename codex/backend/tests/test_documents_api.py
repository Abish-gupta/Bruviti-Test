from io import BytesIO

import fitz
from fastapi.testclient import TestClient

from app.main import app
from app.storage import db
from app.storage.files import DocWorkspace


def _pdf_bytes() -> bytes:
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Upload API smoke document")
    data = doc.tobytes()
    doc.close()
    return data


def test_upload_pdf_creates_document_and_source_file():
    with TestClient(app) as client:
        response = client.post(
            "/api/documents",
            files=[("files", ("guide.pdf", BytesIO(_pdf_bytes()), "application/pdf"))],
        )

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["documents"]) == 1
    document = payload["documents"][0]
    assert document["filename"] == "guide.pdf"
    assert document["status"] == "uploaded"
    assert DocWorkspace(document["id"]).source_pdf.exists()


def test_list_documents_includes_uploaded_pdf():
    with TestClient(app) as client:
        upload = client.post(
            "/api/documents",
            files=[("files", ("listed.pdf", BytesIO(_pdf_bytes()), "application/pdf"))],
        ).json()
        doc_id = upload["documents"][0]["id"]

        response = client.get("/api/documents")

    assert response.status_code == 200
    ids = {document["id"] for document in response.json()["documents"]}
    assert doc_id in ids


def test_upload_rejects_non_pdf():
    with TestClient(app) as client:
        response = client.post(
            "/api/documents",
            files=[("files", ("notes.txt", BytesIO(b"not a pdf"), "text/plain"))],
        )

    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]


def test_upload_rejects_pdf_extension_with_invalid_bytes():
    with TestClient(app) as client:
        response = client.post(
            "/api/documents",
            files=[("files", ("fake.pdf", BytesIO(b"not a pdf"), "application/pdf"))],
        )

    assert response.status_code == 400
    assert "PDF" in response.json()["detail"]


def test_process_document_creates_queued_job(monkeypatch):
    scheduled = []

    async def fake_run_process_job(job_id):
        scheduled.append(job_id)

    monkeypatch.setattr("app.api.routes_documents.run_process_job", fake_run_process_job)

    with TestClient(app) as client:
        upload = client.post(
            "/api/documents",
            files=[("files", ("process.pdf", BytesIO(_pdf_bytes()), "application/pdf"))],
        ).json()
        doc_id = upload["documents"][0]["id"]

        response = client.post(f"/api/documents/{doc_id}/process")

    assert response.status_code == 200
    job = response.json()["job"]
    assert job["id"].startswith("job_")
    assert job["doc_id"] == doc_id
    assert job["kind"] == "process"
    assert job["status"] == "queued"
    assert db.get_job(job["id"])["doc_id"] == doc_id
    assert db.get_document(doc_id)["status"] == "processing"
    assert scheduled == [job["id"]]


def test_process_unknown_document_returns_404():
    with TestClient(app) as client:
        response = client.post("/api/documents/doc_missing/process")

    assert response.status_code == 404

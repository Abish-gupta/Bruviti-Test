from uuid import uuid4

from fastapi.testclient import TestClient

from app.main import app
from app.storage import db


def test_get_job_returns_persisted_status():
    db.init_db()
    doc_id = f"doc_jobs_api_{uuid4().hex[:8]}"
    job_id = f"job_jobs_api_{uuid4().hex[:8]}"
    db.create_document(doc_id, "jobs-api.pdf")
    db.create_job(job_id, "process", doc_id)
    db.update_job(job_id, status="running", progress=0.5, message="Halfway")

    with TestClient(app) as client:
        response = client.get(f"/api/jobs/{job_id}")

    assert response.status_code == 200
    job = response.json()["job"]
    assert job["id"] == job_id
    assert job["doc_id"] == doc_id
    assert job["kind"] == "process"
    assert job["status"] == "running"
    assert job["progress"] == 0.5
    assert job["message"] == "Halfway"


def test_get_missing_job_returns_404():
    db.init_db()

    with TestClient(app) as client:
        response = client.get("/api/jobs/job_missing")

    assert response.status_code == 404

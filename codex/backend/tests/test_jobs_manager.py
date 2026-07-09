import pytest
from uuid import uuid4

from app.jobs.manager import run_process_job
from app.storage import db


def _create_process_job(doc_id_prefix="doc_job_test", job_id_prefix="job_test"):
    db.init_db()
    suffix = uuid4().hex[:8]
    doc_id = f"{doc_id_prefix}_{suffix}"
    job_id = f"{job_id_prefix}_{suffix}"
    db.create_document(doc_id, "job-test.pdf")
    db.create_job(job_id, "process", doc_id)
    return job_id, doc_id


async def test_run_process_job_marks_completed_and_records_progress():
    job_id, doc_id = _create_process_job("doc_job_success", "job_success")
    seen = []

    async def fake_ingest(document_id, *, progress):
        seen.append(document_id)
        assert db.get_document(document_id)["status"] == "processing"
        progress(0.25, "Quarter done")
        return {"num_pages": 2}

    await run_process_job(job_id, ingest=fake_ingest)

    job = db.get_job(job_id)
    assert seen == [doc_id]
    assert job["status"] == "completed"
    assert job["progress"] == 1.0
    assert job["message"] == "Completed"
    assert job["error"] is None


async def test_run_process_job_marks_failed_on_error():
    job_id, doc_id = _create_process_job("doc_job_fail", "job_fail")

    async def fake_ingest(document_id, *, progress):
        raise RuntimeError("OCR unavailable")

    await run_process_job(job_id, ingest=fake_ingest)

    job = db.get_job(job_id)
    assert job["status"] == "failed"
    assert job["error"] == "OCR unavailable"
    document = db.get_document(doc_id)
    assert document["status"] == "failed"
    assert document["error"] == "OCR unavailable"


async def test_run_process_job_rejects_missing_job():
    db.init_db()
    with pytest.raises(KeyError):
        await run_process_job("job_missing")

import wave

from fastapi.testclient import TestClient

from app.main import app
from app.storage import db
from app.storage.files import DocWorkspace


def _processed_document(doc_id: str = "doc_artifact", filename: str = "artifact.pdf") -> tuple[str, DocWorkspace]:
    db.init_db()
    db.create_document(doc_id, filename)
    db.update_document(doc_id, status="ready", num_pages=1)
    workspace = DocWorkspace(doc_id).ensure()
    workspace.write_json(workspace.extract_path, [{"page": 1, "text": "Artifact source text", "method": "text"}])
    return doc_id, workspace


def test_post_summary_generates_persists_and_returns_artifact(monkeypatch):
    doc_id, workspace = _processed_document("doc_summary", "summary.pdf")
    expected = {"executive_summary": "Short summary", "key_concepts": [], "takeaways": []}

    async def fake_generate_summary(llm, passed_doc_id, doc_name):
        assert llm == "fake-llm"
        assert passed_doc_id == doc_id
        assert doc_name == "summary.pdf"
        return expected

    monkeypatch.setattr("app.api.routes_artifacts.get_llm", lambda: "fake-llm")
    monkeypatch.setattr("app.api.routes_artifacts.generate_summary", fake_generate_summary)

    with TestClient(app) as client:
        response = client.post(f"/api/artifacts/{doc_id}/summary")

    assert response.status_code == 200
    assert response.json() == {"artifact": expected}
    assert workspace.read_json(workspace.artifact_path("summary")) == expected


def test_post_quiz_uses_full_text_and_persists(monkeypatch):
    doc_id, workspace = _processed_document("doc_quiz", "quiz.pdf")
    expected = {"questions": [{"question": "Q?", "options": ["A", "B"], "answer_index": 0, "explanation": "Because"}]}

    async def fake_generate_quiz(llm, doc_name, content):
        assert llm == "fake-llm"
        assert doc_name == "quiz.pdf"
        assert "## Page 1" in content
        assert "Artifact source text" in content
        return expected

    monkeypatch.setattr("app.api.routes_artifacts.get_llm", lambda: "fake-llm")
    monkeypatch.setattr("app.api.routes_artifacts.generate_quiz", fake_generate_quiz)

    with TestClient(app) as client:
        response = client.post(f"/api/artifacts/{doc_id}/quiz")

    assert response.status_code == 200
    assert response.json() == {"artifact": expected}
    assert workspace.read_json(workspace.artifact_path("quiz")) == expected


def test_get_artifact_returns_persisted_json():
    doc_id, workspace = _processed_document("doc_get", "get.pdf")
    artifact = {"title": "Script", "turns": [], "hosts": ["Maya", "Devin"]}
    workspace.write_json(workspace.artifact_path("script"), artifact)

    with TestClient(app) as client:
        response = client.get(f"/api/artifacts/{doc_id}/script")

    assert response.status_code == 200
    assert response.json() == {"artifact": artifact}


def test_download_artifact_returns_file():
    doc_id, workspace = _processed_document("doc_download", "download.pdf")
    artifact = {"questions": []}
    workspace.write_json(workspace.artifact_path("quiz"), artifact)

    with TestClient(app) as client:
        response = client.get(f"/api/artifacts/{doc_id}/quiz/download")

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == artifact


def test_post_audio_uses_persisted_script_and_writes_wav():
    doc_id, workspace = _processed_document("doc_audio", "audio.pdf")
    script = {
        "title": "Audio Script",
        "hosts": ["Maya", "Devin"],
        "turns": [{"speaker": "Maya", "text": "Welcome to the audio artifact."}],
    }
    workspace.write_json(workspace.artifact_path("script"), script)

    with TestClient(app) as client:
        response = client.post(f"/api/artifacts/{doc_id}/audio")

    audio_path = workspace.artifact_path("audio")
    assert response.status_code == 200
    assert response.json()["artifact"]["content_type"] == "audio/wav"
    assert response.json()["artifact"]["filename"] == "audio.wav"
    assert audio_path.exists()
    with wave.open(str(audio_path), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getframerate() > 0  # real Piper voices are 22.05kHz
        assert wav_file.getnframes() > 0


def test_download_audio_artifact_returns_wav_content_type():
    doc_id, workspace = _processed_document("doc_audio_download", "audio-download.pdf")
    workspace.write_json(
        workspace.artifact_path("script"),
        {"title": "Audio", "turns": [{"speaker": "Devin", "text": "Download me."}]},
    )

    with TestClient(app) as client:
        create_response = client.post(f"/api/artifacts/{doc_id}/audio")
        response = client.get(f"/api/artifacts/{doc_id}/audio/download")

    assert create_response.status_code == 200
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("audio/wav")
    assert response.content.startswith(b"RIFF")


def test_post_audio_without_script_generates_script_and_writes_wav(monkeypatch):
    doc_id, workspace = _processed_document("doc_audio_missing_script", "missing-script.pdf")
    expected_script = {
        "title": "Generated Script",
        "hosts": ["Maya", "Devin"],
        "turns": [{"speaker": "Maya", "text": "This script was generated for audio."}],
    }

    async def fake_generate_script(llm, doc_name, content):
        assert llm == "fake-llm"
        assert doc_name == "missing-script.pdf"
        assert "Artifact source text" in content
        return expected_script

    monkeypatch.setattr("app.api.routes_artifacts.get_llm", lambda: "fake-llm")
    monkeypatch.setattr("app.api.routes_artifacts.generate_script", fake_generate_script)

    with TestClient(app) as client:
        response = client.post(f"/api/artifacts/{doc_id}/audio")

    audio_path = workspace.artifact_path("audio")
    assert response.status_code == 200
    assert workspace.read_json(workspace.artifact_path("script")) == expected_script
    assert response.json()["artifact"]["content_type"] == "audio/wav"
    assert audio_path.exists()


def test_artifact_unknown_document_returns_404():
    with TestClient(app) as client:
        response = client.get("/api/artifacts/doc_missing/summary")

    assert response.status_code == 404


def test_artifact_missing_file_returns_404():
    doc_id, _workspace = _processed_document("doc_missing_artifact", "missing.pdf")

    with TestClient(app) as client:
        response = client.get(f"/api/artifacts/{doc_id}/summary")

    assert response.status_code == 404


def test_post_unprocessed_document_returns_400():
    db.init_db()
    doc_id = "doc_unprocessed"
    db.create_document(doc_id, "unprocessed.pdf")
    DocWorkspace(doc_id).ensure()

    with TestClient(app) as client:
        response = client.post(f"/api/artifacts/{doc_id}/summary")

    assert response.status_code == 400

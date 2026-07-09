from __future__ import annotations

from typing import Literal

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.generation.audio import generate_audio
from app.generation.context import full_text
from app.generation.quiz import generate_quiz
from app.generation.script import generate_script
from app.generation.summary import generate_summary
from app.llm import get_llm
from app.storage import db
from app.storage.files import DocWorkspace

ArtifactKind = Literal["summary", "quiz", "script", "audio"]

router = APIRouter(prefix="/api/artifacts", tags=["artifacts"])


def _document_or_404(doc_id: str) -> dict:
    document = db.get_document(doc_id)
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found.")
    return document


def _workspace_for_processed_document(doc_id: str) -> tuple[dict, DocWorkspace]:
    document = _document_or_404(doc_id)
    workspace = DocWorkspace(doc_id).ensure()
    if document.get("status") != "ready" or not workspace.extract_path.exists():
        raise HTTPException(status_code=400, detail="Document has not been processed.")
    return document, workspace


async def _generate_artifact(kind: ArtifactKind, doc_id: str, doc_name: str) -> dict:
    llm = get_llm()
    if kind == "summary":
        return await generate_summary(llm, doc_id, doc_name)

    content = full_text(doc_id)
    if not content.strip():
        raise HTTPException(status_code=400, detail="Document has no extracted text.")
    if kind == "quiz":
        return await generate_quiz(llm, doc_name, content)
    return await generate_script(llm, doc_name, content)


@router.post("/{doc_id}/{kind}")
async def create_artifact(doc_id: str, kind: ArtifactKind) -> dict:
    document, workspace = _workspace_for_processed_document(doc_id)
    if kind == "audio":
        script_path = workspace.artifact_path("script")
        if not script_path.exists():
            script = await _generate_artifact("script", doc_id, document["filename"])
            workspace.write_json(script_path, script)
        metadata = generate_audio(workspace.read_json(script_path), workspace.artifact_path("audio"))
        return {"artifact": metadata}

    artifact = await _generate_artifact(kind, doc_id, document["filename"])
    workspace.write_json(workspace.artifact_path(kind), artifact)
    return {"artifact": artifact}


@router.get("/{doc_id}/{kind}")
def get_artifact(doc_id: str, kind: ArtifactKind) -> dict:
    _document_or_404(doc_id)
    workspace = DocWorkspace(doc_id)
    path = workspace.artifact_path(kind)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Artifact not found.")
    if kind == "audio":
        return {
            "artifact": {
                "kind": "audio",
                "filename": path.name,
                "content_type": "audio/wav",
                "bytes": path.stat().st_size,
            }
        }
    return {"artifact": workspace.read_json(path)}


@router.get("/{doc_id}/{kind}/download")
def download_artifact(doc_id: str, kind: ArtifactKind) -> FileResponse:
    _document_or_404(doc_id)
    path = DocWorkspace(doc_id).artifact_path(kind)
    if not path.exists():
        raise HTTPException(status_code=404, detail="Artifact not found.")
    if kind == "audio":
        return FileResponse(path, media_type="audio/wav", filename=path.name)
    return FileResponse(path, media_type="application/json", filename=path.name)

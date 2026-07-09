"""FastAPI application entrypoint.

Wires configuration, the database, and API routers. Routers are added in later
phases; for now the app exposes health and a credential/LLM readiness probe so
we can verify the backend end-to-end from the start.
"""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app import __version__
from app.api.routes_artifacts import router as artifacts_router
from app.api.routes_documents import router as documents_router
from app.api.routes_jobs import router as jobs_router
from app.api.routes_qa import router as qa_router
from app.config import CredentialError, ensure_dirs, get_settings, resolve_credential
from app.storage.db import init_db


@asynccontextmanager
async def lifespan(app: FastAPI):
    ensure_dirs()
    init_db()
    yield


app = FastAPI(
    title="Document Intelligence Studio",
    version=__version__,
    summary="Turn PDFs into summaries, podcasts, quizzes, and grounded Q&A.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=list(get_settings().cors_allow_origins),
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(documents_router)
app.include_router(jobs_router)
app.include_router(artifacts_router)
app.include_router(qa_router)


@app.get("/health", tags=["system"])
async def health() -> dict:
    """Liveness plus whether an LLM credential is available (value never shown)."""
    try:
        cred = resolve_credential()
        llm = {"available": True, "kind": cred.kind}
    except CredentialError as exc:
        llm = {"available": False, "reason": str(exc)}
    return {"status": "ok", "version": __version__, "llm": llm}

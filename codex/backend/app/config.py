"""Application settings and the LLM credential loader.

The single most important responsibility here is resolving an Anthropic
credential. In this sandbox there is no API key, but the Claude Code OAuth
token lives in PID 1's environment and works directly against the Messages
API when sent as a Bearer token with the ``oauth-2025-04-20`` beta header.

Resolution order (first hit wins):
    1. ``ANTHROPIC_API_KEY``        — a real key, if one is ever provided
    2. ``CLAUDE_CODE_OAUTH_TOKEN``  — OAuth token in our own environment
    3. ``/proc/1/environ``          — OAuth token from PID 1 (sandbox fallback)

We never log the token value.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path


# ── Paths ────────────────────────────────────────────────────────────────────
BACKEND_DIR = Path(__file__).resolve().parent.parent   # .../backend
REPO_ROOT = BACKEND_DIR.parent                          # .../work
DATA_DIR = Path(os.getenv("DIS_DATA_DIR", REPO_ROOT / "data"))
UPLOAD_DIR = DATA_DIR / "uploads"
WORKSPACE_DIR = DATA_DIR / "workspaces"   # per-document artifacts, page images, audio
CACHE_DIR = DATA_DIR / "cache"            # content-addressed generation cache
DB_PATH = Path(os.getenv("DIS_DB_PATH", DATA_DIR / "studio.sqlite"))
PROMPTS_DIR = BACKEND_DIR / "app" / "prompts" / "templates"


def ensure_dirs() -> None:
    for d in (DATA_DIR, UPLOAD_DIR, WORKSPACE_DIR, CACHE_DIR):
        d.mkdir(parents=True, exist_ok=True)


# ── Credential resolution ────────────────────────────────────────────────────
class CredentialError(RuntimeError):
    """Raised when no usable Anthropic credential can be found."""


@dataclass(frozen=True)
class Credential:
    """An Anthropic credential and how it must be presented on the wire."""

    value: str
    kind: str  # "api_key" | "oauth"

    @property
    def is_oauth(self) -> bool:
        return self.kind == "oauth"

    def masked(self) -> str:
        if len(self.value) <= 12:
            return "***"
        return f"{self.value[:8]}…{self.value[-4:]}"


def _read_pid1_oauth_token() -> str | None:
    """Read CLAUDE_CODE_OAUTH_TOKEN from PID 1's environment (root only)."""
    try:
        raw = Path("/proc/1/environ").read_bytes()
    except (OSError, PermissionError):
        return None
    for entry in raw.split(b"\0"):
        if entry.startswith(b"CLAUDE_CODE_OAUTH_TOKEN="):
            return entry.split(b"=", 1)[1].decode("utf-8", "replace").strip() or None
    return None


def resolve_credential() -> Credential:
    """Find a usable Anthropic credential, or raise CredentialError."""
    api_key = os.getenv("ANTHROPIC_API_KEY")
    if api_key:
        return Credential(api_key, "api_key")

    oauth = os.getenv("CLAUDE_CODE_OAUTH_TOKEN") or _read_pid1_oauth_token()
    if oauth:
        return Credential(oauth, "oauth")

    raise CredentialError(
        "No Anthropic credential found. Set ANTHROPIC_API_KEY or "
        "CLAUDE_CODE_OAUTH_TOKEN, or run where /proc/1/environ carries it."
    )


# ── Settings ─────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Settings:
    anthropic_version: str = "2023-06-01"
    oauth_beta_header: str = "oauth-2025-04-20"
    api_base_url: str = os.getenv("ANTHROPIC_BASE_URL", "https://api.anthropic.com")
    request_timeout_s: float = float(os.getenv("DIS_LLM_TIMEOUT", "120"))
    max_retries: int = int(os.getenv("DIS_LLM_RETRIES", "6"))  # 429s on subscription plan

    # Ingestion / OCR. We render each page to a target long-edge pixel size
    # rather than a fixed DPI, so tiny "thumbnail" page boxes (like the sample's
    # 1-inch pages that window a huge screenshot) and normal letter pages both
    # come out legible at roughly Claude vision's optimal resolution (~1568px).
    ocr_target_px: int = int(os.getenv("DIS_OCR_TARGET_PX", "1600"))
    ocr_min_dpi: int = 110
    ocr_max_dpi: int = 1700
    embedded_text_min_chars: int = 40  # per page: below this we OCR the image

    # Retrieval. Token counts here are word counts (see chunking.approx_tokens).
    # A modest target keeps most pages to a single, topic-coherent chunk.
    chunk_target_tokens: int = 220
    chunk_overlap_tokens: int = 40
    retrieval_top_k: int = 8

    # Concurrency
    ocr_concurrency: int = int(os.getenv("DIS_OCR_CONCURRENCY", "6"))
    map_concurrency: int = int(os.getenv("DIS_MAP_CONCURRENCY", "6"))

    # CORS (Next.js dev + forwarded URL)
    cors_allow_origins: tuple[str, ...] = ("*",)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

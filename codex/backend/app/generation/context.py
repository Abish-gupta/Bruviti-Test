"""Shared helpers for turning a processed document into LLM context.

Generators (summary, quiz, script, …) work from the extracted per-page text.
For long documents we batch pages to fit a character budget so map-reduce and
digest building scale past a single model context window.
"""

from __future__ import annotations

from app.storage.files import DocWorkspace


def load_pages(doc_id: str) -> list[dict]:
    """Return [{page, text, method}] from the ingestion step."""
    ws = DocWorkspace(doc_id)
    if not ws.extract_path.exists():
        return []
    return ws.read_json(ws.extract_path)


def _page_block(page: dict) -> str:
    return f"## Page {page['page']}\n{page['text'].strip()}"


def full_text(doc_id: str) -> str:
    """All pages concatenated with page markers (for small documents)."""
    return "\n\n".join(_page_block(p) for p in load_pages(doc_id) if p.get("text", "").strip())


def batch_pages(pages: list[dict], *, max_chars: int = 24_000) -> list[str]:
    """Group pages into text blocks under ``max_chars`` each, preserving order."""
    batches: list[str] = []
    current: list[str] = []
    size = 0
    for page in pages:
        block = _page_block(page)
        if not block.strip():
            continue
        if current and size + len(block) > max_chars:
            batches.append("\n\n".join(current))
            current, size = [], 0
        current.append(block)
        size += len(block)
    if current:
        batches.append("\n\n".join(current))
    return batches

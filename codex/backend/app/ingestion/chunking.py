"""Page-anchored text chunking for retrieval and citations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable


@dataclass(frozen=True)
class Chunk:
    doc_id: str
    index: int
    text: str
    pages: list[int]

    @property
    def page(self) -> int:
        return min(self.pages)


@dataclass(frozen=True)
class _Unit:
    page: int
    text: str


def approx_tokens(text: str) -> int:
    return len(text.split())


def chunk_pages(
    doc_id: str,
    pages: Iterable[dict],
    *,
    target_tokens: int,
    overlap_tokens: int,
) -> list[Chunk]:
    """Chunk each page independently so every chunk cites exactly one page.

    Long pages split into overlapping chunks; short pages stay whole. Chunks
    never span page boundaries, which keeps citations precise — important when
    each page is a self-contained topic (as in troubleshooting guides).
    """
    chunks: list[Chunk] = []
    for page_data in pages:
        units = _paragraph_units(page_data)
        if not units:
            continue
        current: list[_Unit] = []
        for unit in units:
            current.append(unit)
            if _units_tokens(current) >= target_tokens:
                _append_chunk(chunks, doc_id, current)
                current = _overlap_tail(current, overlap_tokens)
        # Emit the remainder unless it only repeats the chunk just flushed.
        if current and (not chunks or _chunk_text(current) != chunks[-1].text):
            _append_chunk(chunks, doc_id, current)
    return chunks


def _paragraph_units(page_data: dict) -> list[_Unit]:
    page_number = int(page_data["page"])
    paragraphs = str(page_data.get("text", "")).split("\n\n")
    return [_Unit(page_number, p.strip()) for p in paragraphs if p.strip()]


def _append_chunk(chunks: list[Chunk], doc_id: str, units: list[_Unit]) -> None:
    chunks.append(
        Chunk(
            doc_id=doc_id,
            index=len(chunks),
            text=_chunk_text(units),
            pages=sorted({unit.page for unit in units}),
        )
    )


def _overlap_tail(units: list[_Unit], overlap_tokens: int) -> list[_Unit]:
    if overlap_tokens <= 0:
        return []

    selected: list[_Unit] = []
    total = 0
    for unit in reversed(units):
        selected.append(unit)
        total += approx_tokens(unit.text)
        if total >= overlap_tokens:
            break
    return list(reversed(selected))


def _units_tokens(units: list[_Unit]) -> int:
    return sum(approx_tokens(unit.text) for unit in units)


def _chunk_text(units: list[_Unit]) -> str:
    return "\n\n".join(unit.text for unit in units)

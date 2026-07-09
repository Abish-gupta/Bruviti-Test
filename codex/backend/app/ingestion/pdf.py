"""PDF loading via PyMuPDF: render each page to a PNG and pull any embedded text.

PyMuPDF needs no system packages (no poppler), renders at arbitrary DPI, and
exposes embedded text when the PDF has it. Pages that are pure images come back
with empty ``embedded_text`` — the OCR step handles those.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF


@dataclass(frozen=True)
class PageContent:
    page: int          # 1-based
    image_png: bytes   # rendered page, for OCR + thumbnails
    embedded_text: str # text already in the PDF (empty for scanned pages)


def _dpi_for_target(page: "fitz.Page", target_px: int, min_dpi: int, max_dpi: int) -> int:
    """DPI that renders this page's long edge to ~target_px, clamped.

    ponytail: assumes the long edge holds a readable amount of content. A single
    page that is itself a huge tall strip would be squished — tile it if that
    case ever appears (it doesn't here: the sample's giant image is split across
    many small page boxes, each a legible slice).
    """
    long_pt = max(page.rect.width, page.rect.height) or 1.0
    dpi = target_px * 72.0 / long_pt
    return round(max(min_dpi, min(max_dpi, dpi)))


def render_and_extract(
    pdf_path: Path | str,
    *,
    dpi: int | None = None,
    target_px: int = 1600,
    min_dpi: int = 110,
    max_dpi: int = 1700,
) -> list[PageContent]:
    """Render every page to PNG (targeting a legible size) and extract text."""
    pages: list[PageContent] = []
    with fitz.open(pdf_path) as doc:
        for i, page in enumerate(doc):
            render_dpi = dpi or _dpi_for_target(page, target_px, min_dpi, max_dpi)
            pix = page.get_pixmap(dpi=render_dpi)
            pages.append(
                PageContent(
                    page=i + 1,
                    image_png=pix.tobytes("png"),
                    embedded_text=(page.get_text() or "").strip(),
                )
            )
    return pages


def page_count(pdf_path: Path | str) -> int:
    with fitz.open(pdf_path) as doc:
        return doc.page_count


def is_scanned_page(embedded_text: str, *, min_chars: int) -> bool:
    return len(embedded_text.strip()) < min_chars

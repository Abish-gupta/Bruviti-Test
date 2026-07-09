from io import BytesIO

import fitz
from PIL import Image

from app.ingestion.pdf import is_scanned_page, page_count, render_and_extract


def _text_pdf(path):
    doc = fitz.open()
    page = doc.new_page()
    page.insert_text((72, 72), "Compressor service mode resets after ten minutes.")
    doc.new_page()
    doc.save(path)
    doc.close()


def _image_pdf(path):
    image = Image.new("RGB", (80, 60), color="white")
    buffer = BytesIO()
    image.save(buffer, format="PNG")

    doc = fitz.open()
    page = doc.new_page(width=80, height=60)
    page.insert_image(page.rect, stream=buffer.getvalue())
    doc.save(path)
    doc.close()


def test_page_count_reads_pdf(tmp_path):
    pdf_path = tmp_path / "two-pages.pdf"
    _text_pdf(pdf_path)

    assert page_count(pdf_path) == 2


def test_render_and_extract_embedded_text(tmp_path):
    pdf_path = tmp_path / "text.pdf"
    _text_pdf(pdf_path)

    pages = render_and_extract(pdf_path, dpi=72)

    assert len(pages) == 2
    assert pages[0].page == 1
    assert "Compressor service mode" in pages[0].embedded_text
    assert pages[0].image_png.startswith(b"\x89PNG")


def test_image_only_page_is_scanned_candidate(tmp_path):
    pdf_path = tmp_path / "scan.pdf"
    _image_pdf(pdf_path)

    pages = render_and_extract(pdf_path, dpi=72)

    assert len(pages) == 1
    assert pages[0].image_png.startswith(b"\x89PNG")
    assert pages[0].embedded_text == ""
    assert is_scanned_page(pages[0].embedded_text, min_chars=40) is True


def test_substantial_embedded_text_is_not_scanned():
    text = "word " * 20

    assert is_scanned_page(text, min_chars=40) is False

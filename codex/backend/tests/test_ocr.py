from app.ingestion.ocr import extract_document, extract_page
from app.ingestion.pdf import PageContent


class FakeLLM:
    def __init__(self, text="ocr text"):
        self.text = text
        self.calls = 0

    async def describe_image(self, image, prompt, **kwargs):
        self.calls += 1
        return self.text


async def test_extract_page_uses_embedded_text_without_llm():
    llm = FakeLLM()
    page = PageContent(
        page=1,
        image_png=b"embedded-page-image",
        embedded_text="This page already has enough embedded text for extraction.",
    )

    result = await extract_page(llm, page)

    assert result.page == 1
    assert result.text == page.embedded_text
    assert result.method == "embedded"
    assert llm.calls == 0


async def test_extract_page_ocr_uses_llm_and_cache():
    image = b"scan-page-image-unique-test-ocr-cache"
    first_llm = FakeLLM("cached OCR result")
    page = PageContent(page=2, image_png=image, embedded_text="")

    first = await extract_page(first_llm, page)
    second = await extract_page(FakeLLM("should not be used"), page)

    assert first.text == "cached OCR result"
    assert first.method == "ocr"
    assert first_llm.calls == 1
    assert second.text == "cached OCR result"


async def test_extract_document_preserves_page_order_and_reports_progress():
    llm = FakeLLM("ocr text")
    pages = [
        PageContent(page=2, image_png=b"scan-page-two", embedded_text=""),
        PageContent(
            page=1,
            image_png=b"embedded-page-one",
            embedded_text="This embedded page has enough text to skip OCR.",
        ),
    ]
    progress = []

    results = await extract_document(
        llm,
        pages,
        on_page=lambda done, total: progress.append((done, total)),
    )

    assert [result.page for result in results] == [2, 1]
    assert [result.method for result in results] == ["ocr", "embedded"]
    assert progress == [(1, 2), (2, 2)]

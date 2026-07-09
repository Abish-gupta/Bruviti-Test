"""QA finalisation is pure logic → test-first.

Covers citation-marker parsing, grounded detection, and the not-found sentinel.
"""

from app.generation.qa import NOT_FOUND, Source, _finalize


def _src(n: int, page: int) -> Source:
    return Source(n=n, doc_id="d", doc_name="doc.pdf", page=page, pages=[page], text="…", score=1.0)


def test_grounded_answer_collects_cited_sources():
    sources = [_src(1, 5), _src(2, 6), _src(3, 7)]
    r = _finalize("q", "Run it 4 minutes [1]. Also check the valve [3].", sources)
    assert r.grounded is True
    assert [s.page for s in r.cited] == [5, 7]  # only 1 and 3 referenced
    assert len(r.retrieved) == 3


def test_not_found_is_not_grounded():
    sources = [_src(1, 5)]
    r = _finalize("q", NOT_FOUND, sources)
    assert r.grounded is False
    assert r.cited == []


def test_not_found_with_trailing_explanation_still_flagged():
    sources = [_src(1, 5)]
    answer = NOT_FOUND + " The sources are about refrigerators."
    r = _finalize("q", answer, sources)
    assert r.grounded is False


def test_page_label_single_and_range():
    assert _src(1, 5).page_label == "p.5"
    s = Source(n=1, doc_id="d", doc_name="doc.pdf", page=5, pages=[5, 6, 7], text="x", score=1.0)
    assert s.page_label == "pp.5–7"

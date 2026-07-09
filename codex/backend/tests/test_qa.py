"""QA parsing/finalisation is pure logic → test-first.

Covers citation-marker parsing, grounded detection, the not-found sentinel, and
conflict mapping (only cross-document, multi-sided disagreements survive).
"""

from app.generation.qa import (
    NOT_FOUND,
    Source,
    _cited_sources,
    _finalize,
    _grounded,
    _map_conflicts,
)


def _src(n: int, page: int, doc_name: str = "doc.pdf") -> Source:
    return Source(n=n, doc_id=doc_name, doc_name=doc_name, page=page, pages=[page], text="…", score=1.0)


def test_grounded_detection():
    assert _grounded("Run it 4 minutes [1].") is True
    assert _grounded(NOT_FOUND) is False
    assert _grounded(NOT_FOUND + " It's about fridges.") is False
    assert _grounded("") is False


def test_cited_sources_collects_only_referenced():
    sources = [_src(1, 5), _src(2, 6), _src(3, 7)]
    cited = _cited_sources("Run it 4 minutes [1]. Also check the valve [3].", sources)
    assert [s.page for s in cited] == [5, 7]


def test_finalize_from_structured_payload():
    sources = [_src(1, 5), _src(2, 6)]
    data = {"answer": "Set it to 37°F [1].", "grounded": True, "conflicts": []}
    r = _finalize("q", data, sources)
    assert r.grounded is True
    assert [s.page for s in r.cited] == [5]
    assert r.conflicts == []


def test_conflict_requires_two_documents():
    a = _src(1, 5, "manualA.pdf")
    b = _src(2, 9, "manualB.pdf")
    same_doc = _src(3, 6, "manualA.pdf")
    raw = [
        {"summary": "Temp setting differs", "positions": [
            {"source": 1, "claim": "37°F"}, {"source": 2, "claim": "40°F"}]},
        {"summary": "Same doc, not a real conflict", "positions": [
            {"source": 1, "claim": "x"}, {"source": 3, "claim": "y"}]},
    ]
    mapped = _map_conflicts(raw, [a, b, same_doc])
    assert len(mapped) == 1
    assert mapped[0]["summary"] == "Temp setting differs"
    assert {p["doc_name"] for p in mapped[0]["positions"]} == {"manualA.pdf", "manualB.pdf"}


def test_page_label_single_and_range():
    assert _src(1, 5).page_label == "p.5"
    s = Source(n=1, doc_id="d", doc_name="d.pdf", page=5, pages=[5, 6, 7], text="x", score=1.0)
    assert s.page_label == "pp.5–7"

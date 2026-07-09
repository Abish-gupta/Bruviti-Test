"""Chunking is pure logic → test-first.

Contract:
- chunks stay near the target size (allowing some slack),
- every chunk carries the page(s) it came from (for citations),
- all source text is represented,
- consecutive chunks overlap (context continuity for retrieval).
"""

from app.ingestion.chunking import chunk_pages, approx_tokens


def _pages(n_paras_per_page=6, n_pages=4):
    pages = []
    for p in range(1, n_pages + 1):
        paras = [f"Page {p} paragraph {i} " + "word " * 40 for i in range(n_paras_per_page)]
        pages.append({"page": p, "text": "\n\n".join(paras)})
    return pages


def test_chunks_respect_target_and_carry_pages():
    pages = _pages()
    chunks = chunk_pages("doc1", pages, target_tokens=200, overlap_tokens=40)
    assert chunks, "should produce chunks"
    for c in chunks:
        assert c.doc_id == "doc1"
        assert c.pages and c.page == min(c.pages)
        # allow slack: a single oversized paragraph may exceed target
        assert approx_tokens(c.text) <= 200 * 2
    # ids are unique and ordered
    assert [c.index for c in chunks] == list(range(len(chunks)))


def test_all_pages_covered():
    pages = _pages(n_pages=4)
    chunks = chunk_pages("doc1", pages, target_tokens=150, overlap_tokens=30)
    covered = {p for c in chunks for p in c.pages}
    assert covered == {1, 2, 3, 4}


def test_consecutive_chunks_overlap():
    pages = _pages(n_paras_per_page=10, n_pages=1)
    chunks = chunk_pages("doc1", pages, target_tokens=150, overlap_tokens=50)
    assert len(chunks) >= 2
    # the tail of chunk[0] should reappear at the head of chunk[1]
    tail = chunks[0].text[-60:]
    assert any(word in chunks[1].text for word in tail.split()[:5])


def test_empty_pages_ignored():
    pages = [{"page": 1, "text": "   "}, {"page": 2, "text": "real content here " * 20}]
    chunks = chunk_pages("doc1", pages, target_tokens=100, overlap_tokens=20)
    assert all(c.pages == [2] for c in chunks)

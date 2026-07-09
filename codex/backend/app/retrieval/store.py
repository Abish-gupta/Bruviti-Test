"""Load persisted chunks into an in-memory corpus for retrieval.

At our scale (hundreds of chunks) building the index per request is cheap and
keeps the system stateless between queries. Each corpus chunk knows its source
document and page(s) so answers can be cited.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.storage import db
from app.storage.files import DocWorkspace


@dataclass(frozen=True)
class CorpusChunk:
    doc_id: str
    doc_name: str
    index: int
    text: str
    pages: list[int]
    page: int

    @property
    def gid(self) -> str:
        return f"{self.doc_id}:{self.index}"


def load_corpus(doc_ids: list[str]) -> list[CorpusChunk]:
    corpus: list[CorpusChunk] = []
    for doc_id in doc_ids:
        ws = DocWorkspace(doc_id)
        if not ws.chunks_path.exists():
            continue
        doc = db.get_document(doc_id)
        doc_name = doc["filename"] if doc else doc_id
        for c in ws.read_json(ws.chunks_path):
            corpus.append(
                CorpusChunk(
                    doc_id=doc_id,
                    doc_name=doc_name,
                    index=c["index"],
                    text=c["text"],
                    pages=c["pages"],
                    page=c["page"],
                )
            )
    return corpus

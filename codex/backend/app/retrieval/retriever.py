"""Hybrid retrieval: BM25 (lexical) fused with dense embeddings via RRF.

BM25 always runs (deterministic, zero downloads); dense retrieval joins in when
embeddings are available. Reciprocal Rank Fusion blends the two ranked lists,
so exact term matches (part numbers, error codes) and paraphrased questions are
both served well.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from rank_bm25 import BM25Okapi

from app.retrieval.embeddings import get_embedder
from app.retrieval.fusion import reciprocal_rank_fusion, tokenize
from app.retrieval.store import CorpusChunk, load_corpus


@dataclass(frozen=True)
class RetrievedChunk:
    chunk: CorpusChunk
    score: float

    def citation(self) -> str:
        pages = self.chunk.pages
        span = f"p.{pages[0]}" if len(pages) == 1 else f"pp.{pages[0]}–{pages[-1]}"
        return f"{self.chunk.doc_name} ({span})"


class Retriever:
    def __init__(self, corpus: list[CorpusChunk]) -> None:
        self.corpus = corpus
        self._bm25 = BM25Okapi([tokenize(c.text) for c in corpus]) if corpus else None
        self._embedder = None
        self._matrix: np.ndarray | None = None
        embedder = get_embedder()
        if embedder and corpus:
            self._embedder = embedder
            self._matrix = embedder.encode([c.text for c in corpus])

    @classmethod
    def for_docs(cls, doc_ids: list[str]) -> "Retriever":
        return cls(load_corpus(doc_ids))

    @property
    def uses_embeddings(self) -> bool:
        return self._matrix is not None

    def search(self, query: str, *, top_k: int = 8) -> list[RetrievedChunk]:
        if not self.corpus:
            return []

        rankings: list[list[str]] = [self._bm25_ranking(query)]
        if self._matrix is not None and self._embedder is not None:
            rankings.append(self._dense_ranking(query))

        fused = reciprocal_rank_fusion(rankings)
        top = sorted(fused, key=fused.get, reverse=True)[:top_k]
        by_gid = {c.gid: c for c in self.corpus}
        return [RetrievedChunk(chunk=by_gid[gid], score=fused[gid]) for gid in top]

    # ── per-method rankings (id lists, best first) ─────────────────────────────
    def _bm25_ranking(self, query: str) -> list[str]:
        scores = self._bm25.get_scores(tokenize(query))
        order = np.argsort(scores)[::-1]
        return [self.corpus[i].gid for i in order if scores[i] > 0]

    def _dense_ranking(self, query: str) -> list[str]:
        q = self._embedder.encode([query])[0]
        sims = self._matrix @ q
        order = np.argsort(sims)[::-1]
        return [self.corpus[i].gid for i in order]

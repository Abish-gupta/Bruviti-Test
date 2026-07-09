"""Lexical tokenisation and Reciprocal Rank Fusion.

RRF combines several ranked lists without needing their scores to be
comparable: an item's fused score is the sum of ``1/(k+rank)`` over the lists
it appears in. It is simple, robust, and the standard way to blend BM25 with
dense retrieval.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Sequence

_WORD = re.compile(r"[a-z0-9]+")


def tokenize(text: str) -> list[str]:
    return _WORD.findall(text.lower())


def reciprocal_rank_fusion(rankings: Sequence[Sequence[str]], *, k: int = 60) -> dict[str, float]:
    """Fuse ranked id-lists into a single {id: score} map (higher = better)."""
    scores: dict[str, float] = defaultdict(float)
    for ranking in rankings:
        for rank, item_id in enumerate(ranking):
            scores[item_id] += 1.0 / (k + rank + 1)
    return dict(scores)

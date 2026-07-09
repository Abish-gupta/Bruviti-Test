"""Retrieval fusion + tokenisation are pure logic → test-first."""

from app.retrieval.fusion import reciprocal_rank_fusion, tokenize


def test_tokenize_lowercases_and_splits():
    assert tokenize("Ice-Maker RESET, part #A12!") == ["ice", "maker", "reset", "part", "a12"]


def test_rrf_rewards_agreement_across_rankers():
    # "a" and "b" each appear at ranks 0 and 1 across the two lists → they tie
    # and both must beat items that appear in only one list.
    bm25 = ["a", "b", "c"]
    dense = ["b", "a", "d"]
    scores = reciprocal_rank_fusion([bm25, dense], k=60)
    assert scores["a"] == scores["b"]
    assert scores["a"] > scores["c"]
    assert scores["b"] > scores["d"]


def test_rrf_handles_single_ranker():
    scores = reciprocal_rank_fusion([["x", "y", "z"]], k=60)
    assert scores["x"] > scores["y"] > scores["z"]


def test_rrf_empty():
    assert reciprocal_rank_fusion([]) == {}

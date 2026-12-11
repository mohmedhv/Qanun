import pytest

from src.search.relevance_decision import decide_relevance


def candidate(cid, rrf, e5, **extra):
    return {
        "cite_id": cid,
        "score": rrf,
        "semantic_score": e5,
        **extra,
    }


def test_semantic_reranking():
    results = [
        candidate("a", 0.0327, 0.87),
        candidate("b", 0.0321, 0.91),
    ]

    decision = decide_relevance(results)

    assert decision["predicted_cite_id"] == "b"
    assert decision["abstained"] is False
    assert decision["legal_evidence_verified"] is False


def test_reject_low_semantic_score():
    results = [candidate("a", 0.0327, 0.79)]
    assert decide_relevance(results)["abstained"]


def test_reject_low_rrf_score():
    results = [candidate("a", 0.029, 0.93)]
    assert decide_relevance(results)["abstained"]


def test_graph_only_node_is_not_legal_evidence():
    results = [
        candidate("a", 0.033, 0.95, graph_expanded=True)
    ]
    assert decide_relevance(results)["abstained"]


def test_empty_results():
    decision = decide_relevance([])
    assert decision["abstained"]
    assert decision["predicted_cite_id"] is None


@pytest.mark.parametrize("score", [None, float("nan"), float("inf")])
def test_invalid_semantic_scores(score):
    results = [candidate("a", 0.033, score)]
    assert decide_relevance(results)["abstained"]


def test_threshold_boundaries():
    results = [candidate("a", 0.032, 0.85)]
    assert not decide_relevance(results)["abstained"]


def test_does_not_modify_original_results():
    results = [
        candidate("a", 0.0327, 0.87),
        candidate("b", 0.0321, 0.91),
    ]

    before = [dict(r) for r in results]
    decide_relevance(results)
    assert results == before


def test_top_k_limit():
    results = [
        candidate("a", 0.0327, 0.70),
        candidate("b", 0.0321, 0.95),
    ]
    assert decide_relevance(results, top_k=1)["abstained"]


def test_duplicate_citations():
    results = [
        candidate("a", 0.0327, 0.87),
        candidate("a", 0.0321, 0.95),
        candidate("b", 0.0321, 0.91),
    ]

    decision = decide_relevance(results)

    assert decision["examined_candidates"] == 2
    assert decision["predicted_cite_id"] == "b"

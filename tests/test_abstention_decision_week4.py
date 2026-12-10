import pytest

from src.search.abstention_decision import decide_abstention
from src.search.abstention_eval import evaluate_abstention


def test_accepts_supported_article():
    results = [{"cite_id": "article-73", "score": 0.8}]
    decision = decide_abstention(results, threshold=0.5)

    assert decision["abstained"] is False
    assert decision["predicted_cite_id"] == "article-73"


def test_abstains_below_threshold():
    results = [{"cite_id": "article-73", "score": 0.2}]
    decision = decide_abstention(results, threshold=0.5)

    assert decision["abstained"] is True
    assert decision["predicted_cite_id"] is None


def test_abstains_without_articles():
    results = [{
        "graph_node_id": "text:loi-91-29",
        "graph_expanded": True,
        "score": 0.9,
    }]

    decision = decide_abstention(results, threshold=0.5)

    assert decision["abstained"] is True
    assert decision["reason"] == "no_article_candidate"


def test_none_evaluation_uses_real_decision():
    results = [{"cite_id": "article-73", "score": 0.2}]
    decision = decide_abstention(results, threshold=0.5)

    evaluation = evaluate_abstention(
        "NONE",
        decision["predicted_cite_id"],
        decision["abstained"],
    )

    assert evaluation["abstention_correct"] == 1


def test_invalid_threshold():
    for threshold in [None, True, float("nan"), float("inf")]:
        with pytest.raises(ValueError):
            decide_abstention([], threshold)


def test_empty_results():
    decision = decide_abstention([], threshold=0.5)
    assert decision["abstained"] is True
    assert decision["top_score"] is None

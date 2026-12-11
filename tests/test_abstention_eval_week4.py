import pytest

from src.search.abstention_eval import (
    is_none_question,
    evaluate_citation,
    evaluate_abstention,
)


def test_none_detection():
    assert is_none_question("NONE")
    assert is_none_question(" none ")
    assert not is_none_question("loi-90-11-art-73")


def test_normal_citation_hit():
    result = evaluate_citation(
        "article-73",
        ["article-12", "article-73", "article-87"],
    )
    assert result["rank"] == 2
    assert result["hit@1"] == 0
    assert result["hit@3"] == 1
    assert result["hit@5"] == 1
    assert result["mrr@5"] == 0.5


def test_none_correct_abstention():
    result = evaluate_abstention("NONE", None, True)
    assert result["abstention_correct"] == 1
    assert result["false_citation"] == 0


def test_none_false_citation():
    result = evaluate_abstention("NONE", "article-73", False)
    assert result["abstention_correct"] == 0
    assert result["false_citation"] == 1


def test_none_without_explicit_abstention():
    result = evaluate_abstention("NONE", None, False)
    assert result["abstention_correct"] == 0


def test_none_excluded_from_citation_metrics():
    with pytest.raises(ValueError):
        evaluate_citation("NONE", ["article-73"])

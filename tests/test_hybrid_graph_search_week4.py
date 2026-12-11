from unittest.mock import patch

import pytest

from src.search.hybrid_graph_search import hybrid_graph_search


def test_retrieval_passes_date_to_search_and_graph():
    seed = [{"article_id": "loi-90-11-art-73", "cite_id": "loi-90-11-art-73"}]

    with patch(
        "src.search.hybrid_graph_search.search",
        return_value=seed,
    ) as mock_search, patch(
        "src.search.hybrid_graph_search.hybrid_graph_rank",
        return_value=[dict(seed[0])],
    ) as mock_rank:

        results = hybrid_graph_search(
            "Article 73",
            date="1995-01-01",
            k=3,
        )

    mock_search.assert_called_once_with(
        "Article 73", date="1995-01-01", k=10
    )
    mock_rank.assert_called_once_with(
        seed, k=3, date="1995-01-01", relation=None
    )
    assert len(results) == 1
    assert results[0]["requested_date"] == "1995-01-01"


def test_empty_search_returns_empty_results():
    with patch(
        "src.search.hybrid_graph_search.search",
        return_value=[],
    ):
        assert hybrid_graph_search("Unknown article") == []


def test_graph_evidence_requires_verification_when_unverified():
    seed = [{"article_id": "loi-90-11-art-73"}]
    graph_result = {
        "graph_node_id": "text:loi-91-29",
        "graph_expanded": True,
        "temporal_status": "effective_date_unverified",
    }

    with patch(
        "src.search.hybrid_graph_search.search",
        return_value=seed,
    ), patch(
        "src.search.hybrid_graph_search.hybrid_graph_rank",
        return_value=[graph_result],
    ):
        results = hybrid_graph_search("Modification article 73")

    assert results[0]["evidence_type"] == "graph_relation"
    assert results[0]["requires_legal_verification"] is True
    assert results[0]["legal_evidence_verified"] is False


def test_invalid_inputs():
    for question in ["", "   ", None]:
        with pytest.raises(ValueError):
            hybrid_graph_search(question)

    for k in [0, -1, True, 2.5]:
        with pytest.raises(ValueError):
            hybrid_graph_search("Article 73", k=k)

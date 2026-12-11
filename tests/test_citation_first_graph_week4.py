from unittest.mock import patch

from src.search.citation_first_graph_search import (
    citation_first_graph_search,
)


def test_citation_order_preserved():
    citations = [
        {"cite_id": "article-5", "article_id": "article-5", "score": 0.03},
        {"cite_id": "article-6", "article_id": "article-6", "score": 0.02},
    ]

    with patch(
        "src.search.citation_first_graph_search.search",
        return_value=citations,
    ), patch(
        "src.search.citation_first_graph_search.expand_with_graph",
        side_effect=lambda results, **kwargs: results,
    ):
        output = citation_first_graph_search("Test", k=2)

    assert [r["cite_id"] for r in output] == [
        "article-5", "article-6"
    ]
    assert all(r["graph_evidence"] == [] for r in output)


def test_graph_evidence_attached():
    citation = {"cite_id": "article-73", "article_id": "article-73"}

    graph = {
        "graph_expanded": True,
        "graph_node_id": "text:loi-91-29",
        "relation": "modifies",
        "temporal_status": "effective_date_unverified",
    }

    with patch(
        "src.search.citation_first_graph_search.search",
        return_value=[citation],
    ), patch(
        "src.search.citation_first_graph_search.expand_with_graph",
        return_value=[citation, graph],
    ):
        output = citation_first_graph_search("Article 73")

    assert output[0]["cite_id"] == "article-73"
    assert output[0]["graph_evidence"][0]["relation"] == "modifies"
    assert (
        output[0]["graph_evidence"][0]["temporal_status"]
        == "effective_date_unverified"
    )

"""P4 Week 4: citation-first search with graph evidence."""

from src.search.search_service import search
from src.search.graph_aware_search import expand_with_graph


def citation_first_graph_search(
    question, date=None, k=5, relation=None
):
    """Keep legal citations ranked; attach graph evidence separately."""

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question must be non-empty")

    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer")

    citations = search(question, date=date, k=k)
    enriched = []

    for result in citations:
        article = dict(result)

        expanded = expand_with_graph(
            [article],
            date=date,
            max_neighbors=10,
        )

        evidence = [
            {
                "graph_node_id": item.get("graph_node_id"),
                "relation": item.get("relation"),
                "temporal_status": item.get("temporal_status"),
                "relation_status": item.get("relation_status"),
                "source_url": item.get("relation_source_url"),
            }
            for item in expanded
            if item.get("graph_expanded")
            and (
                relation is None
                or item.get("relation") == relation
            )
        ]

        article["graph_evidence"] = evidence
        article["retrieval_method"] = "hybrid_graph_citation_first"

        enriched.append(article)

    return enriched

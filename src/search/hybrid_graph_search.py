"""P4 Week 4: hybrid search with graph evidence.

The original search() implementation remains unchanged.
"""

from src.search.search_service import search
from src.search.graph_ranker import hybrid_graph_rank


def hybrid_graph_search(question, date=None, k=5, relation=None):
    """Return hybrid results enriched with knowledge graph neighbours.

    Graph evidence with unverified temporal status is retained
    with its warning; it is not treated as legally verified.
    """

    if not isinstance(question, str) or not question.strip():
        raise ValueError("Question must be a non-empty string")

    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer")

    # Retrieve more seeds because graph neighbours can occupy ranking slots.
    hybrid_results = search(question, date=date, k=max(10, k))

    if not hybrid_results:
        return []

    results = hybrid_graph_rank(
        hybrid_results,
        k=k,
        date=date,
        relation=relation,
    )

    for result in results:
        result["requested_date"] = date
        result["legal_evidence_verified"] = False

        if result.get("graph_expanded"):
            result["evidence_type"] = "graph_relation"
            result["requires_legal_verification"] = (
                result.get("temporal_status") != "p3_version_match"
            )
        else:
            result["evidence_type"] = "legal_article"
            result["requires_legal_verification"] = (
                not result.get("version_verified", False)
            )

    return results

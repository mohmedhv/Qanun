"""P4 Week 4: explicit abstention decision.

Thresholds are supplied by the caller and must be calibrated
on development data, never on the held-out test set.
"""

from math import isfinite


def decide_abstention(results, threshold):
    """Decide whether to return the highest-ranked legal citation.

    Only real article results can support a citation decision.
    Graph-only neighbours are evidence, not direct citations.
    """

    if not isinstance(threshold, (int, float)) or isinstance(threshold, bool):
        raise ValueError("threshold must be numeric")

    if not isfinite(threshold):
        raise ValueError("threshold must be finite")

    articles = [
        r for r in results
        if not r.get("graph_expanded")
        and r.get("cite_id")
    ]

    if not articles:
        return {
            "abstained": True,
            "predicted_cite_id": None,
            "top_score": None,
            "reason": "no_article_candidate",
        }

    top = articles[0]
    score = float(top["score"])

    if not isfinite(score):
        raise ValueError("Candidate score must be finite")

    abstained = score < threshold

    return {
        "abstained": abstained,
        "predicted_cite_id": None if abstained else top["cite_id"],
        "top_score": score,
        "reason": (
            "below_threshold"
            if abstained
            else "citation_accepted"
        ),
    }

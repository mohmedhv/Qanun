"""Experimental semantic relevance decision.

Development thresholds are not certified legal confidence.
This module does not replace temporal or source validation.
"""

from math import isfinite


def finite_score(value):
    try:
        return value is not None and isfinite(float(value))
    except (TypeError, ValueError, OverflowError):
        return False


def decide_relevance(
    results,
    min_rrf=0.032,
    min_e5=0.85,
    top_k=5,
):
    if not finite_score(min_rrf) or not finite_score(min_e5):
        raise ValueError("Thresholds must be finite")

    min_rrf = float(min_rrf)
    min_e5 = float(min_e5)

    if min_rrf < 0 or not -1 <= min_e5 <= 1:
        raise ValueError("Invalid relevance thresholds")

    if not isinstance(top_k, int) or top_k < 1:
        raise ValueError("top_k must be a positive integer")

    legal = []
    seen = set()

    for result in results:
        cid = result.get("cite_id")

        if (
            result.get("graph_expanded")
            or not cid
            or cid in seen
        ):
            continue

        seen.add(cid)
        legal.append(result)

    candidates = legal[:top_k]

    eligible = [
        r for r in candidates
        if finite_score(r.get("score"))
        and finite_score(r.get("semantic_score"))
        and float(r["score"]) >= min_rrf
        and float(r["semantic_score"]) >= min_e5
    ]

    selected = max(
        eligible,
        key=lambda r: (
            float(r["semantic_score"]),
            float(r["score"]),
        ),
        default=None,
    )

    return {
        "strategy": "semantic_rerank_v3",
        "abstained": selected is None,
        "predicted_cite_id": (
            selected["cite_id"] if selected else None
        ),
        "selected_candidate": (
            dict(selected) if selected else None
        ),
        "eligible_candidates": len(eligible),
        "examined_candidates": len(candidates),
        "min_rrf": min_rrf,
        "min_e5": min_e5,
        "legal_evidence_verified": False,
        "reason": (
            "relevance_gate_passed"
            if selected
            else "insufficient_relevance"
        ),
    }

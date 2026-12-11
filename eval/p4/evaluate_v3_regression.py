import csv
import json
import os
import subprocess
from collections import Counter
from pathlib import Path
from statistics import mean

os.environ["JURIDEAZOR_SEARCH_METHOD"] = "hybrid"

from src.search.search_service import search
from src.search.hybrid_graph_search import hybrid_graph_search
from src.search.abstention_decision import decide_abstention
from src.search.relevance_decision import decide_relevance

from eval.p4.evaluate_independent_week4 import (
    legal_articles,
    score_retrieval,
    check_frozen,
)

ROOT = Path("eval/p4")
QUESTIONS = Path("eval/independent/questions.csv")

MIN_RRF = 0.032
MIN_E5 = 0.85
POOL_K = 20
TOP_K = 5


def main():

    check_frozen()

    calibration = json.loads(
        (ROOT / "week4_abstention_calibration.json")
        .read_text(encoding="utf-8")
    )

    assert calibration["frozen_questions_used"] is False

    threshold = float(calibration["threshold"])

    with QUESTIONS.open(
        encoding="utf-8-sig", newline=""
    ) as f:
        questions = list(csv.DictReader(f))

    assert len(questions) == 10

    methods = {
        "hybrid": search,
        "hybrid_graph": hybrid_graph_search,
    }

    rows = []

    for q in questions:

        expected = [
            x.strip()
            for x in q["expected_cite_id"].split(";")
            if x.strip()
        ]

        is_none = expected == ["NONE"]

        for method, retrieve in methods.items():

            raw = retrieve(
                q["question"],
                date=q["date"] or None,
                k=POOL_K
            )

            legal = legal_articles(raw)[:TOP_K]
            ids = [r["cite_id"] for r in legal]

            ranking = (
                {} if is_none
                else score_retrieval(expected, ids)
            )

            decisions = {
                "V1": decide_abstention(legal, threshold),

                "V3": decide_relevance(
                    legal,
                    min_rrf=MIN_RRF,
                    min_e5=MIN_E5,
                    top_k=TOP_K
                ),
            }

            for strategy, decision in decisions.items():

                predicted = decision["predicted_cite_id"]

                if is_none:
                    outcome = (
                        "correct_none_abstention"
                        if decision["abstained"]
                        and predicted is None
                        else "false_citation_on_none"
                    )

                elif decision["abstained"]:
                    outcome = "answerable_abstention"

                elif predicted not in expected:
                    outcome = "wrong_acceptance"

                elif len(expected) > 1:
                    outcome = "partial_reference_acceptance"

                else:
                    outcome = "matching_reference_acceptance"

                rows.append({
                    "question_id": q["question_id"],
                    "date": q["date"],
                    "method": method,
                    "strategy": strategy,
                    "expected": expected,
                    "top5": ids,
                    "predicted": predicted,
                    "abstained": decision["abstained"],
                    "outcome": outcome,
                    "graph_only_count": sum(
                        bool(r.get("graph_expanded"))
                        for r in raw
                    ),
                    **ranking,
                })

                print(
                    q["question_id"],
                    method,
                    strategy,
                    predicted or "ABSTAIN",
                    outcome
                )

    summary = {}

    for method in methods:
        for strategy in ["V1", "V3"]:

            selected = [
                r for r in rows
                if r["method"] == method
                and r["strategy"] == strategy
            ]

            answerable = [
                r for r in selected
                if r["expected"] != ["NONE"]
            ]

            counts = Counter(
                r["outcome"] for r in selected
            )

            summary[f"{method}_{strategy}"] = {
                "answerable_n": len(answerable),
                "none_n": len(selected) - len(answerable),
                "hit_at_5": mean(
                    r["hit_at_5"] for r in answerable
                ),
                "recall_at_5": mean(
                    r["recall_at_5"] for r in answerable
                ),
                "full_hit_at_5": mean(
                    r["full_hit_at_5"] for r in answerable
                ),
                "mrr_at_5": mean(
                    r["mrr_at_5"] for r in answerable
                ),
                "outcomes": dict(counts),
            }

    check_frozen()

    output = {
        "evaluation_type": "regression_not_independent",
        "commit": subprocess.check_output(
            ["git", "rev-parse", "HEAD"],
            text=True
        ).strip(),
        "min_rrf": MIN_RRF,
        "min_e5": MIN_E5,
        "original_threshold": threshold,
        "candidate_pool": POOL_K,
        "top_k": TOP_K,
        "summary": summary,
        "per_question": rows,
    }

    path = ROOT / "week4_v3_regression.json"

    path.write_text(
        json.dumps(output, indent=2) + "\n",
        encoding="utf-8"
    )

    print("\n=== REGRESSION SUMMARY ===")
    print(json.dumps(summary, indent=2))
    print("Saved:", path)


if __name__ == "__main__":
    main()

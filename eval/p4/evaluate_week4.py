import csv
import json
import os
from collections import Counter
from pathlib import Path

# Use the same hybrid retrieval configuration for all methods.
os.environ["JURIDEAZOR_SEARCH_METHOD"] = "hybrid"

from src.search.search_service import search
from src.search.hybrid_graph_search import hybrid_graph_search
from src.search.citation_first_graph_search import citation_first_graph_search


ROOT = Path(".")
QUESTIONS = ROOT / "eval/p4/questions.csv"
OUTPUT = ROOT / "eval/p4/week4_final_per_question.csv"
SUMMARY = ROOT / "eval/p4/week4_final_summary.json"

TOP_K = 5
GRAPH_K = 20


def load_questions():
    with QUESTIONS.open(encoding="utf-8-sig", newline="") as f:
        rows = list(csv.DictReader(f))

    if not rows:
        raise ValueError("Questions dataset is empty")

    ids = [r["question_id"] for r in rows]

    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate question IDs")

    for row in rows:
        if row["split"] not in {"dev", "test"}:
            raise ValueError("Invalid split: " + row["split"])

        if not row["expected_cite_id"].strip():
            raise ValueError("Missing expected citation")

    return rows


def legal_articles(results):
    """Exclude graph-only nodes from legal citation ranking."""
    return [
        r for r in results
        if not r.get("graph_expanded")
        and r.get("cite_id")
    ]


def citation_rank(results, expected):
    for rank, result in enumerate(results, 1):
        if result["cite_id"] == expected:
            return rank
    return None


def metrics(rows):
    normal = [r for r in rows if r["rank"] is not None]
    total = len(rows)

    hits = {
        k: sum(
            r["rank"] is not None and r["rank"] <= k
            for r in rows
        )
        for k in (1, 3, 5)
    }

    reciprocal = [
        1 / r["rank"]
        if r["rank"] is not None and r["rank"] <= 5
        else 0
        for r in rows
    ]

    return {
        "n": total,
        "hit@1": hits[1],
        "hit@3": hits[3],
        "hit@5": hits[5],
        "recall@1": hits[1] / total if total else None,
        "recall@3": hits[3] / total if total else None,
        "recall@5": hits[5] / total if total else None,
        "mrr@5": sum(reciprocal) / total if total else None,
        "misses": total - len(normal),
    }


def main():
    questions = load_questions()
    output_rows = []

    graph_stats = {
        "hybrid_graph": {
            "graph_only_results": 0,
            "unverified_temporal": 0,
            "relation_count": Counter(),
        },
        "citation_first_graph": {
            "graph_evidence": 0,
            "unverified_temporal": 0,
            "relation_count": Counter(),
        },
    }

    print("WEEK 4 FINAL EVALUATION")
    print("Questions:", len(questions))

    for index, question in enumerate(questions, 1):
        qid = question["question_id"]
        query = question["question"]
        expected = question["expected_cite_id"]
        split = question["split"]

        print(f"[{index}/{len(questions)}] {qid}")

        # Method 1: Original hybrid search.
        hybrid = search(query, k=GRAPH_K)
        hybrid_legal = legal_articles(hybrid)

        # Method 2: Hybrid graph ranking.
        # A larger mixed candidate pool allows graph nodes to be
        # excluded before measuring legal citation ranking.
        graph = hybrid_graph_search(query, k=GRAPH_K)
        graph_legal = legal_articles(graph)

        # Method 3: Citation-first graph search.
        citation_first = citation_first_graph_search(
            query, k=GRAPH_K
        )
        citation_legal = legal_articles(citation_first)

        methods = [
            ("hybrid", hybrid_legal),
            ("hybrid_graph", graph_legal),
            ("citation_first_graph", citation_legal),
        ]

        for method, results in methods:
            rank = citation_rank(results[:TOP_K], expected)

            output_rows.append({
                "question_id": qid,
                "split": split,
                "method": method,
                "expected_cite_id": expected,
                "rank": rank,
                "hit1": int(rank == 1),
                "hit3": int(rank is not None and rank <= 3),
                "hit5": int(rank is not None and rank <= 5),
                "top5": ";".join(
                    r["cite_id"] for r in results[:TOP_K]
                ),
            })

        # Count graph-only evidence independently.
        graph_only = [
            r for r in graph if r.get("graph_expanded")
        ]

        graph_stats["hybrid_graph"]["graph_only_results"] += len(
            graph_only
        )

        graph_stats["hybrid_graph"]["unverified_temporal"] += sum(
            r.get("temporal_status") != "p3_version_match"
            for r in graph_only
        )

        graph_stats["hybrid_graph"]["relation_count"].update(
            r.get("relation", "unknown") for r in graph_only
        )

        evidence = [
            e
            for article in citation_first
            for e in article.get("graph_evidence", [])
        ]

        graph_stats["citation_first_graph"]["graph_evidence"] += len(
            evidence
        )

        graph_stats["citation_first_graph"]["unverified_temporal"] += sum(
            e.get("temporal_status") != "p3_version_match"
            for e in evidence
        )

        graph_stats["citation_first_graph"]["relation_count"].update(
            e.get("relation", "unknown") for e in evidence
        )

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)

    fields = [
        "question_id", "split", "method",
        "expected_cite_id", "rank",
        "hit1", "hit3", "hit5", "top5",
    ]

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(output_rows)

    summary = {}

    for split in ("dev", "test"):
        summary[split] = {}

        for method in (
            "hybrid",
            "hybrid_graph",
            "citation_first_graph",
        ):
            subset = [
                r for r in output_rows
                if r["split"] == split
                and r["method"] == method
            ]

            summary[split][method] = metrics(subset)

    summary["graph_evidence"] = {
        name: {
            "graph_only_results": int(stats.get("graph_only_results", 0)),
            "graph_evidence": int(stats.get("graph_evidence", 0)),
            "unverified_temporal": int(stats["unverified_temporal"]),
            "relation_count": dict(stats["relation_count"]),
        }
        for name, stats in graph_stats.items()
    }

    summary["protocol"] = {
        "dataset": "eval/p4/questions.csv",
        "total_questions": len(questions),
        "dev_questions": sum(r["split"] == "dev" for r in questions),
        "test_questions": sum(r["split"] == "test" for r in questions),
        "citation_metrics": "Legal articles only; graph-only nodes excluded",
        "ranking_metric": "MRR@5",
        "retrieval_configuration": "hybrid",
        "abstention_evaluation": (
            "NOT_EVALUABLE: no NONE questions in the dataset"
        ),
        "legal_verification": (
            "Graph evidence is not automatically legally verified"
        ),
    }

    SUMMARY.write_text(
        json.dumps(summary, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )

    print("\n=== FINAL RESULTS ===")

    for split, methods in summary.items():
        if split not in ("dev", "test"):
            continue

        print("\n", split.upper())

        for method, result in methods.items():
            print(
                method,
                "| Hit@1:", f"{result['recall@1']:.1%}",
                "| Hit@3:", f"{result['recall@3']:.1%}",
                "| Hit@5:", f"{result['recall@5']:.1%}",
                "| MRR@5:", f"{result['mrr@5']:.3f}",
            )

    print("\n=== GRAPH EVIDENCE ===")
    print(json.dumps(summary["graph_evidence"], indent=2))

    print("\nSaved:", OUTPUT)
    print("Saved:", SUMMARY)


if __name__ == "__main__":
    main()

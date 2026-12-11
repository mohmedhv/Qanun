import csv
import json
import os
import hashlib
import subprocess
from datetime import date
from pathlib import Path
from statistics import mean
from eval.independent.validate_questions import file_hash

os.environ["JURIDEAZOR_SEARCH_METHOD"] = "hybrid"

from src.search.search_service import search
from src.search.hybrid_graph_search import hybrid_graph_search
from src.search.abstention_decision import decide_abstention
from src.search.abstention_eval import evaluate_abstention

QUESTIONS = Path("eval/independent/questions.csv")
CALIBRATION = Path("eval/p4/week4_abstention_calibration.json")
OUTPUT = Path("eval/p4/week4_independent_per_question.csv")
SUMMARY = Path("eval/p4/week4_independent_summary.json")

TOP_K = 5
POOL_K = 20


def git(*args):
    return subprocess.check_output(
        ["git", *args], text=True
    ).strip()


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def check_frozen():
    subprocess.run(
        [
            os.sys.executable,
            "-m",
            "eval.independent.validate_questions",
            "--check-frozen"
        ],
        check=True
    )


def legal_articles(results):
    seen = set()
    output = []

    for result in results:
        cid = result.get("cite_id")

        if result.get("graph_expanded") or not cid:
            continue

        if cid not in seen:
            seen.add(cid)
            output.append(result)

    return output


def score_retrieval(expected, ranked_ids):
    ranks = {
        cid: next(
            (
                i for i, retrieved in enumerate(ranked_ids, 1)
                if retrieved == cid
            ),
            None
        )
        for cid in expected
    }

    found = [r for r in ranks.values() if r is not None]
    rank = min(found) if found else None

    return {
        "rank": rank,
        "reference_ranks": json.dumps(ranks),
        "hit_at_5": int(bool(found)),
        "recall_at_5": len(found) / len(expected),
        "full_hit_at_5": int(len(found) == len(expected)),
        "mrr_at_5": 1 / rank if rank else 0
    }


def main():
    check_frozen()

    frozen_hash = file_hash(QUESTIONS)

    with QUESTIONS.open(encoding="utf-8-sig", newline="") as f:
        questions = list(csv.DictReader(f))

    assert len(questions) == 10
    assert len({q["question_id"] for q in questions}) == 10
    assert sum(
        q["expected_cite_id"] == "NONE" for q in questions
    ) == 3

    calibration = json.loads(
        CALIBRATION.read_text(encoding="utf-8")
    )

    assert calibration["frozen_questions_used"] is False
    assert calibration["method"] == "hybrid"
    assert calibration["candidate_pool"] == POOL_K

    threshold = float(calibration["threshold"])

    methods = {
        "hybrid": search,
        "hybrid_graph": hybrid_graph_search
    }

    rows = []

    for q in questions:
        qid = q["question_id"]
        query = q["question"]
        requested_date = q["date"] or None

        none_question = (
            q["expected_cite_id"].strip().upper() == "NONE"
        )

        expected = list(dict.fromkeys(
            x.strip()
            for x in q["expected_cite_id"].split(";")
            if x.strip()
        ))

        for method, retrieve in methods.items():

            raw = retrieve(
                query,
                date=requested_date,
                k=POOL_K
            )

            legal = legal_articles(raw)
            top5 = legal[:TOP_K]

            ranked_ids = [r["cite_id"] for r in top5]

            evidence = [
                r for r in raw
                if r.get("graph_expanded")
            ]

            decision = decide_abstention(
                top5,
                threshold
            )

            row = {
                "question_id": qid,
                "answer_type": q["answer_type"],
                "date": requested_date or "",
                "method": method,
                "expected_cite_id": q["expected_cite_id"],
                "top5": ";".join(ranked_ids),
                "legal_candidates": len(legal),
                "graph_only_results": len(evidence),
                "graph_relations": json.dumps([
                    {
                        "node": r.get("graph_node_id"),
                        "relation": r.get("relation"),
                        "status": r.get("relation_status"),
                        "temporal_status": r.get("temporal_status")
                    }
                    for r in evidence
                ]),
                "rank": None,
                "reference_ranks": None,
                "hit_at_5": None,
                "recall_at_5": None,
                "full_hit_at_5": None,
                "mrr_at_5": None,
                "abstained": decision["abstained"],
                "predicted_cite_id": decision["predicted_cite_id"],
                "top_score": decision["top_score"],
                "decision_reason": decision["reason"],
                "abstention_correct": None,
                "false_citation": None
            }

            if none_question:
                assessment = evaluate_abstention(
                    "NONE",
                    decision["predicted_cite_id"],
                    decision["abstained"]
                )

                row["abstention_correct"] = (
                    assessment["abstention_correct"]
                )

                row["false_citation"] = (
                    assessment["false_citation"]
                )

            else:
                row.update(
                    score_retrieval(expected, ranked_ids)
                )

            rows.append(row)

            print(
                qid,
                method,
                "| Rank:", row["rank"],
                "| Hit@5:", row["hit_at_5"],
                "| Abstained:", row["abstained"],
                "| Correct abstention:", row["abstention_correct"]
            )

    summary = {
        "dataset": str(QUESTIONS),
        "dataset_sha256": frozen_hash,
        "dataset_raw_sha256": sha256(QUESTIONS),
        "dataset_hash_definition": "SHA-256 with CRLF normalized to LF",
        "freeze_commit": git(
            "log", "-1", "--format=%H",
            "--", "eval/independent/FROZEN.txt"
        ),
        "evaluation_commit": git("rev-parse", "HEAD"),
        "evaluation_date": date.today().isoformat(),
        "calibration_sha256": sha256(CALIBRATION),
        "threshold": threshold,
        "candidate_pool": POOL_K,
        "top_k": TOP_K,
        "total_questions": len(questions),
        "graph_nodes_sha256": sha256(
            Path("data/graph/nodes.csv")
        ),
        "graph_edges_sha256": sha256(
            Path("data/graph/edges.csv")
        ),
        "protocol": {
            "ranking": "First 5 legal citations from up to 20 candidates",
            "graph_only_nodes": "Excluded from citation metrics",
            "dates": "Explicit dates passed unchanged; undated queries use current corpus",
            "abstention": "Fixed development-calibrated RRF threshold",
            "citation_metrics": "Answerable questions only, before abstention",
            "recall": "Macro average of fraction of expected citations retrieved",
            "legal_correctness": "Citation retrieval is not proof of answer correctness"
        },
        "metrics": {}
    }

    for method in methods:
        selected = [
            r for r in rows if r["method"] == method
        ]

        answerable = [
            r for r in selected
            if r["answer_type"] != "no_answer"
        ]

        no_answer = [
            r for r in selected
            if r["answer_type"] == "no_answer"
        ]

        assert len(answerable) == 7
        assert len(no_answer) == 3

        summary["metrics"][method] = {
            "answerable_n": len(answerable),
            "no_answer_n": len(no_answer),
            "hit@5": mean(r["hit_at_5"] for r in answerable),
            "recall@5": mean(r["recall_at_5"] for r in answerable),
            "full_hit@5": mean(r["full_hit_at_5"] for r in answerable),
            "mrr@5": mean(r["mrr_at_5"] for r in answerable),
            "correct_abstentions": sum(
                r["abstention_correct"] for r in no_answer
            ),
            "abstention_accuracy": mean(
                r["abstention_correct"] for r in no_answer
            ),
            "false_citations": sum(
                r["false_citation"] for r in no_answer
            ),
            "answerable_abstentions": sum(
                r["abstained"] for r in answerable
            ),
            "graph_only_results": sum(
                r["graph_only_results"] for r in selected
            )
        }

    assert len(rows) == 20
    assert file_hash(QUESTIONS) == frozen_hash
    check_frozen()

    with OUTPUT.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(rows[0])
        )

        writer.writeheader()
        writer.writerows(rows)

    SUMMARY.write_text(
        json.dumps(summary, indent=2) + "\n",
        encoding="utf-8"
    )

    print("\n=== FINAL INDEPENDENT RESULTS ===")
    print(json.dumps(summary["metrics"], indent=2))
    print("\nSaved:", OUTPUT)
    print("Saved:", SUMMARY)


if __name__ == "__main__":
    main()

import csv
import json
import math
import os
import subprocess
from pathlib import Path

os.environ["JURIDEAZOR_SEARCH_METHOD"] = "hybrid"

from src.search.search_service import search
from src.search.abstention_decision import decide_abstention

QUESTIONS = Path("eval/p4/questions.csv")
OUTPUT = Path("eval/p4/week4_abstention_calibration.json")

with QUESTIONS.open(encoding="utf-8-sig", newline="") as f:
    dev = [
        q for q in csv.DictReader(f)
        if q["split"] == "dev"
    ]

assert len(dev) == 10

# Separate development examples, never frozen questions.
negative_dev = [
    {
        "question_id": "CAL-N01",
        "question": "Quel est le taux de TVA en Algerie ?",
        "expected_cite_id": "NONE"
    },
    {
        "question_id": "CAL-N02",
        "question": "Quel est le taux de cotisation salariale a la CNAS ?",
        "expected_cite_id": "NONE"
    },
    {
        "question_id": "CAL-N03",
        "question": "Quelle est la peine pour le vol d'une voiture ?",
        "expected_cite_id": "NONE"
    },
    {
        "question_id": "CAL-N04",
        "question": "Comment obtenir la nationalite canadienne ?",
        "expected_cite_id": "NONE"
    }
]

rows = []

for q in dev + negative_dev:
    results = search(
        q["question"],
        date=q.get("date") or None,
        k=20
    )

    top = results[0] if results else None
    expected = q["expected_cite_id"]
    predicted = top["cite_id"] if top else None
    score = float(top["score"]) if top else None

    supported = (
        expected != "NONE"
        and predicted == expected
    )

    rows.append({
        "question_id": q["question_id"],
        "question": q["question"],
        "expected": expected,
        "predicted": predicted,
        "score": score,
        "supported_top_citation": supported
    })

    print(
        q["question_id"],
        "| Score:", score,
        "| Supported:", supported
    )

scores = sorted({
    r["score"] for r in rows
    if r["score"] is not None
})

assert scores, "No retrieval scores available"

thresholds = scores + [
    math.nextafter(scores[-1], math.inf)
]

positives = [r for r in rows if r["supported_top_citation"]]
negatives = [r for r in rows if not r["supported_top_citation"]]

assert positives and negatives

def assess(threshold):
    def accepts(row):
        return (
            row["score"] is not None
            and row["score"] >= threshold
        )

    tpr = sum(accepts(r) for r in positives) / len(positives)
    tnr = sum(not accepts(r) for r in negatives) / len(negatives)

    return {
        "threshold": threshold,
        "supported_acceptance_rate": tpr,
        "unsupported_rejection_rate": tnr,
        "balanced_accuracy": (tpr + tnr) / 2
    }

candidates = [assess(t) for t in thresholds]

best = max(
    candidates,
    key=lambda r: (
        r["balanced_accuracy"],
        r["supported_acceptance_rate"],
        -r["threshold"]
    )
)

threshold = best["threshold"]

for row in rows:
    results = (
        [{
            "cite_id": row["predicted"],
            "score": row["score"]
        }]
        if row["predicted"] is not None
        else []
    )

    row["decision"] = decide_abstention(
        results,
        threshold
    )

output = {
    "method": "hybrid",
    "candidate_pool": 20,
    "calibration_commit": subprocess.check_output(
        ["git", "rev-parse", "HEAD"],
        text=True
    ).strip(),
    "dataset": "Old dev split + 4 development negatives",
    "negative_review": "PENDING independent review",
    "frozen_questions_used": False,
    "threshold_selection": "Maximum balanced accuracy",
    "threshold": threshold,
    "calibration_metrics": best,
    "candidates": candidates,
    "per_question": rows
}

OUTPUT.write_text(
    json.dumps(output, indent=2) + "\n",
    encoding="utf-8"
)

print("\n=== CALIBRATION RESULTS ===")
print(json.dumps(best, indent=2))
print("Saved:", OUTPUT)

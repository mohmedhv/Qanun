"""Presentation adapter for the team's existing P5 chain and evaluation artifacts."""
import csv
import json
from pathlib import Path
from collections import Counter

CASES = ("C1_dated", "C2_amended_since", "C3_hierarchy", "C4_refusal")
MODEL = "openai/gpt-oss-120b"

def read_csv(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))

def saved_demo(root, case):
    if case not in CASES:
        raise ValueError("Unknown saved case")
    d = json.loads((root / "eval/chains" / (case + ".json")).read_text(encoding="utf-8-sig"))
    return public_chain(d, "saved historical example (2026-12-04)")

def public_chain(d, provenance):
    keys = ("question", "rules", "refused", "answer", "api_calls", "new_call_needed", "trace", "skipped", "citations_valid", "versions_valid")
    out = {k:d[k] for k in keys if k in d}
    out["provenance"] = provenance
    out["answer_approved"] = False
    model_step = next((step for step in d.get("trace", []) if step.get("step") == "4 model"), None)
    if provenance.startswith("saved historical"):
        kind = "saved"
    elif model_step is None and d.get("refused") and d.get("api_calls") == 0:
        kind = "rules"
    elif d.get("answer") is None:
        kind = "dry_run"
    elif model_step and d.get("api_calls") == 1 and model_step.get("input", {}).get("cached") is False:
        kind = "provider"
    elif model_step and d.get("api_calls") == 0 and model_step.get("input", {}).get("cached") is True:
        kind = "cache"
    else:
        kind = "unknown"
    out["execution_kind"] = kind
    return out

def comparison(root):
    a = read_csv(root / "eval/baseline_llm_alone.csv")
    b = read_csv(root / "eval/rag_answers.csv")
    by_id = {r["question_id"]:r for r in b}
    pairs = []
    for r in a:
        other = by_id.get(r["question_id"])
        if other is None or other["question"] != r["question"]:
            continue
        pairs.append({"question_id":r["question_id"], "question":r["question"], "llm_answer":r["llm_alone_answer"], "rag_answer":other["rag_answer"], "llm_score":r["is_correct"], "rag_score":other["is_correct"], "llm_error":r["error_type"], "rag_error":other["error_type"]})
    sheet = read_csv(root / "eval/scoring_sheet.csv")
    draft_path = root / "eval/scoring_sheet_review.csv"
    independent = {"questions":len({r["question_id"] for r in sheet}), "answers":len(sheet), "scored":sum(r["is_correct"].strip().lower() in {"yes","partial","no"} and bool(r["scorer_name"].strip()) for r in sheet)}
    if draft_path.is_file():
        draft = read_csv(draft_path)
        fields = ("question_id", "label", "question", "reference_articles", "answer")
        identity = lambda rows: {tuple(r[f] for f in fields) for r in rows}
        if len(draft) == len(sheet) == 30 and len(identity(draft)) == 30 and identity(draft) == identity(sheet) and all(r["is_correct"] in {"yes","partial","no"} for r in draft):
            independent["draft"] = {"status":"Provisional AI-assisted blind scoring; no condition-level results", "counts":dict(Counter(r["is_correct"] for r in draft)), "source_pending":sum(not r["invented_source"].strip() for r in draft), "limitations":"Developer review with AI assistance; IQ10 and source exposure unresolved. Original condition files not available in the shared archive."}
    return {"provenance":"Historical manually scored baseline, 2026-11-26/27; not current chain accuracy", "model":MODEL, "pairs":pairs,
            "llm_counts":dict(Counter(r["llm_score"] for r in pairs)), "rag_counts":dict(Counter(r["rag_score"] for r in pairs)),
            "independent":independent}

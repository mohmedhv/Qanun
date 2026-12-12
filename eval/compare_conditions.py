"""Compare LLM alone, P4 hybrid retrieval, and P4 hybrid + graph on frozen questions.

Conditions (same model, same questions):
  A  llm_alone  - question only, "En droit algérien, ..." (eval/baseline_llm_alone.frame)
  B  hybrid     - P4 hybrid BM25 + E5 search top 5 + system prompt
  C  hybrid_graph - Assia's P4 hybrid + graph search top 5 + system prompt

Default is a DRY RUN: it builds every prompt and prints how many new API calls a real run
would make. No call is made. `--run` is refused unless the questions file matches the
sha256 recorded in eval/frozen_questions.sha256 (written by the question writer when the
set is frozen), so an unfrozen set is never sent.

After a run it writes
  eval/compare_answers.csv    every answer with its condition (for the report, NOT for the scorer)
  eval/scoring_sheet.csv      blinded: conditions shown as X/Y/Z, shuffled per question
  eval/compare_key.csv        the label -> condition key (keep away from the scorer)
The scorer must not be the person who wrote the questions. P5 does not score.

    python -m eval.compare_conditions --questions eval/p4/questions.csv          # dry run
    python -m eval.compare_conditions --questions <frozen.csv> --run             # after approval
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import os
import random
from pathlib import Path

from eval.baseline_llm_alone import frame
from eval.rag_pipeline import SYSTEM_PROMPT_PATH, build_prompt, is_cached
from src.common.config import ROOT

CONDITIONS = {"A": "llm_alone", "B": "hybrid", "C": "hybrid_graph"}
LABELS = ["X", "Y", "Z"]
FROZEN = ROOT / "eval" / "frozen_questions.sha256"
OUT_ANSWERS = ROOT / "eval" / "compare_answers.csv"
OUT_SHEET = ROOT / "eval" / "scoring_sheet.csv"
OUT_KEY = ROOT / "eval" / "compare_key.csv"
SCORE_COLUMNS = ["scorer_name", "is_correct", "error_type", "invented_source", "refused_correctly", "notes"]
SHEET_COLUMNS = ["question_id", "question", "reference_articles", "label", "answer"] + SCORE_COLUMNS
REFERENCE_COLUMNS = ("reference_articles", "expected_article_number", "expected_article_label")
SEED = 20261204


def sha256(path: Path) -> str:
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def is_frozen(path: Path, frozen_file: Path = FROZEN) -> bool:
    """True if the file's sha256 is listed in the freeze file ('<sha256>  <path>' lines)."""
    if not frozen_file.exists():
        return False
    digest = sha256(path)
    return any(line.split()[0] == digest for line in frozen_file.read_text().splitlines() if line.strip())


def load_questions(path: Path) -> list[dict]:
    with Path(path).open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    out = []
    for r in rows:
        ref = next((r[c] for c in REFERENCE_COLUMNS if r.get(c)), "")
        out.append({"question_id": r["question_id"], "question": r["question"].strip(),
                    "category": r.get("category", ""), "date": r.get("date") or None, "reference": ref})
    return out


def _search(question, date, k=5):
    from src.search.search_service import search
    return search(question, date=date, k=k)


def _graph_search(question, date, k=5):
    from src.search.hybrid_graph_search import hybrid_graph_search
    return hybrid_graph_search(question, date=date, k=k)


def plan_jobs(questions: list[dict], config: dict, search_fn=_search,
              graph_search_fn=_graph_search) -> list[dict]:
    """Every (question, condition) prompt, and whether a real run would be a new call."""
    model = config["llm"]["model"]
    system = SYSTEM_PROMPT_PATH.read_text(encoding="utf-8")
    jobs = []
    planned_uncached: set[tuple[str, str, str]] = set()

    def needs_call(system_instruction: str | None, prompt: str | None) -> bool:
        if not prompt:
            return False
        instruction = system_instruction or ""
        if is_cached(model, instruction, prompt, config):
            return False
        identity = (model, instruction, prompt)
        if identity in planned_uncached:
            return False
        planned_uncached.add(identity)
        return True

    for q in questions:
        prompt_a = frame(q["question"], q["category"])
        jobs.append({**q, "condition": "A", "system": None, "prompt": prompt_a,
                     "new_call": needs_call(None, prompt_a)})
        retrieved = search_fn(q["question"], q["date"], 5)
        prompt_b = build_prompt(q["question"], retrieved) if retrieved else None
        jobs.append({**q, "condition": "B", "system": system, "prompt": prompt_b, "retrieved": retrieved,
                     "new_call": needs_call(system, prompt_b)})
        graph_retrieved = graph_search_fn(q["question"], q["date"], 5)
        prompt_c = build_prompt(q["question"], graph_retrieved) if graph_retrieved else None
        jobs.append({**q, "condition": "C", "system": system, "prompt": prompt_c,
                     "retrieved": graph_retrieved,
                     "new_call": needs_call(system, prompt_c)})
    return jobs


def run_jobs(jobs: list[dict], llm, config: dict) -> list[dict]:
    """Answers for every job. Only called after the freeze check and the user's approval."""
    rows = []
    for job in jobs:
        if job["condition"] == "A":
            answer = llm(job["prompt"], config=config)
        else:
            answer = (llm(job["prompt"], system_instruction=job["system"], config=config) if job["prompt"]
                      else "Je ne trouve pas de règle dans le corpus. (aucun article retrouvé)")
        rows.append({"question_id": job["question_id"], "question": job["question"],
                     "reference_articles": job["reference"], "condition": job["condition"],
                     "condition_name": CONDITIONS[job["condition"]], "answer": answer})
    return rows


def blind(rows: list[dict], seed: int = SEED) -> tuple[list[dict], list[dict]]:
    """Scoring sheet with shuffled X/Y/Z labels per question, and the separate key."""
    sheet, key = [], []
    by_q: dict[str, list[dict]] = {}
    for r in rows:
        by_q.setdefault(r["question_id"], []).append(r)
    for qid, answers in by_q.items():
        rng = random.Random(f"{seed}-{qid}")
        order = answers[:]
        rng.shuffle(order)
        for label, r in zip(LABELS, order):
            sheet.append({"question_id": qid, "question": r["question"], "reference_articles": r["reference_articles"],
                          "label": label, "answer": r["answer"], **{c: "" for c in SCORE_COLUMNS}})
            key.append({"question_id": qid, "label": label, "condition": r["condition"],
                        "condition_name": r["condition_name"]})
    return sheet, key


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    with Path(path).open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def summary(jobs: list[dict]) -> dict:
    counts = {c: sum(j["new_call"] for j in jobs if j["condition"] == c) for c in CONDITIONS}
    return {"questions": len({j["question_id"] for j in jobs}), "new_calls": counts, "total": sum(counts.values())}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--questions", required=True, type=Path)
    parser.add_argument("--run", action="store_true", help="make the API calls (frozen set + approval only)")
    args = parser.parse_args()
    # Match the method Assia evaluated; do not inherit a local BM25-only override.
    os.environ["JURIDEAZOR_SEARCH_METHOD"] = "hybrid"
    from src.common.config import load_config
    config = load_config()
    if args.run and not is_frozen(args.questions):
        raise SystemExit(f"Refused: {args.questions} is not frozen (sha256 not in {FROZEN}). No call made.")
    questions = load_questions(args.questions)
    jobs = plan_jobs(questions, config)
    s = summary(jobs)
    print(f"{s['questions']} questions x 3 conditions. New API calls a run would make: "
          f"A={s['new_calls']['A']}, B={s['new_calls']['B']}, C={s['new_calls']['C']}, total={s['total']}")
    print(f"Frozen: {is_frozen(args.questions)} (sha256 {sha256(args.questions)[:16]}...)")
    if not args.run:
        print("Dry run: no API call made.")
        return
    from src.rag.llm_cache import generate_cached
    rows = run_jobs(jobs, generate_cached, config)
    write_csv(OUT_ANSWERS, rows, ["question_id", "question", "reference_articles", "condition", "condition_name", "answer"])
    sheet, key = blind(rows)
    write_csv(OUT_SHEET, sheet, SHEET_COLUMNS)
    write_csv(OUT_KEY, key, ["question_id", "label", "condition", "condition_name"])
    print(f"Wrote {OUT_ANSWERS}, {OUT_SHEET} (for the scorer) and {OUT_KEY} (keep away from the scorer).")


if __name__ == "__main__":
    main()

"""Validate, freeze and check the independent question set.

The file eval/independent/questions.csv holds 10 questions written by a member who did not build the graph.
Every cell is written by hand from the OFFICIAL texts; this script only checks the form and freezes the file.

  python -m eval.independent.validate_questions                 # check the form (empty cells are reported)
  python -m eval.independent.validate_questions --final         # also require verifier, verification date, tracked_by_p3
  python -m eval.independent.validate_questions --freeze        # final check, then write eval/independent/FROZEN.txt
  python -m eval.independent.validate_questions --check-frozen  # fail if the file changed after the freeze

Exit code 0 = no error, 1 = errors (warnings never fail).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QUESTIONS = ROOT / "eval" / "independent" / "questions.csv"
FROZEN = ROOT / "eval" / "independent" / "FROZEN.txt"
GRAPH_NODES = ROOT / "data" / "graph" / "nodes.csv"
OTHER_SETS = [ROOT / "eval" / "questions.csv", ROOT / "eval" / "p4" / "questions.csv"]

COLUMNS = ["question_id", "question", "language", "answer_type", "date", "expected_answer",
           "expected_article_number", "expected_cite_id", "split", "source", "source_url", "how_checked",
           "author", "verifier", "verified_date", "tracked_by_p3", "derived_from_graph"]
ANSWER_TYPES = {"dated", "no_answer", "direct", "combined"}
# Members who built the graph (Ikram), derived the earlier questions from it (Assia) or produced the version data (Mohcem).
FORBIDDEN_AUTHORS = ("ikram", "assia", "mohcem", "mohcene")
LAW_DATE = "1990-04-21"  # date of Law 90-11, given in the course brief
PLACEHOLDERS = ("todo", "à compléter", "a completer", "...", "xxx", "???", "<", ">")
# Accept article identifiers from the law corpus and primary-source instruments
# outside the graph (for example, ordonnance-97-03-art-2). External references
# are still reported as warnings by `known_cite_ids` below.
CITE = re.compile(r"^[a-z][a-z0-9]*(?:-[a-z0-9]+)*-art-[0-9]+(?:-[a-z0-9]+)*$")


def read_rows(path: Path) -> tuple[list[str], list[dict]]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        return list(reader.fieldnames or []), list(reader)


def normalize(text: str) -> str:
    return re.sub(r"\W+", " ", text.lower()).strip()


def valid_iso(value: str) -> bool:
    try:
        date.fromisoformat(value)
        return bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", value))
    except ValueError:
        return False


def known_cite_ids() -> set[str]:
    """cite_ids of the Article nodes of the graph (base articles and articles added by amendments)."""
    if not GRAPH_NODES.exists():
        return set()
    with GRAPH_NODES.open(encoding="utf-8-sig", newline="") as handle:
        return {r["node_id"].split(":", 1)[-1] for r in csv.DictReader(handle) if r.get("entity") == "Article"}


def other_questions() -> set[str]:
    found = set()
    for path in OTHER_SETS:
        if path.exists():
            found |= {normalize(r.get("question", "")) for r in read_rows(path)[1]}
    return found


def validate(header: list[str], rows: list[dict], final: bool = False, expect: int = 10,
             cite_ids: set[str] | None = None, others: set[str] | None = None) -> tuple[list[str], list[str]]:
    errors: list[str] = []
    warnings: list[str] = []
    missing = [c for c in COLUMNS if c not in header]
    if missing:
        return [f"missing columns: {missing}"], warnings
    if len(rows) != expect:
        errors.append(f"{len(rows)} rows, expected {expect}")
    ids = [r["question_id"].strip() for r in rows]
    if len(set(ids)) != len(ids):
        errors.append("duplicate question_id")
    types = [r["answer_type"].strip() for r in rows]
    for kind, minimum in (("dated", 4), ("no_answer", 3)):
        count = types.count(kind)
        if (kind == "dated" and count < minimum) or (kind == "no_answer" and count != minimum):
            errors.append(f"{count} questions of type {kind} (required: {'at least' if kind == 'dated' else 'exactly'} {minimum})")
    seen: set[str] = set()
    for r in rows:
        tag = r["question_id"].strip() or "?"
        def err(msg): errors.append(f"{tag}: {msg}")
        kind = r["answer_type"].strip()
        if kind not in ANSWER_TYPES:
            err(f"answer_type must be one of {sorted(ANSWER_TYPES)}")
        question = r["question"].strip()
        if len(question) < 20:
            err("question is empty or too short")
        key = normalize(question)
        if key and (key in seen or (others and key in others)):
            err("duplicate of another question (in this file or in the original sets)")
        seen.add(key)
        if re.search(r"\barticles?\s+\d", question, re.I):
            warnings.append(f"{tag}: the question names an article number; describe the topic instead so that retrieval is tested")
        for column in ("question", "expected_answer", "source", "how_checked"):
            if any(p in r[column].lower() for p in PLACEHOLDERS):
                err(f"placeholder text in {column}")
        if len(r["expected_answer"].strip()) < 10:
            err("expected_answer is empty or too short")
        if len(r["source"].strip()) < 5:
            err("source is empty (give the Journal officiel issue and page, or the WIPO article)")
        elif not re.search(r"JO|WIPO|Journal|p\.", r["source"]):
            warnings.append(f"{tag}: source does not look like a Journal officiel or WIPO reference")
        if r["derived_from_graph"].strip().lower() != "no":
            err("derived_from_graph must be 'no'")
        author = r["author"].strip()
        if not author:
            err("author is empty")
        elif any(name in author.lower() for name in FORBIDDEN_AUTHORS):
            err("author built the graph, the derived questions or the version data: not independent")
        cites = [c.strip() for c in r["expected_cite_id"].split(";") if c.strip()]
        if kind == "no_answer":
            if cites != ["NONE"]:
                err("a no_answer question must have expected_cite_id = NONE")
            if len(r["how_checked"].strip()) < 15:
                err("how_checked must say how you made sure that no article answers it")
        elif kind in ANSWER_TYPES:
            if not cites:
                err("expected_cite_id is empty")
            for cite in cites:
                if not CITE.match(cite):
                    err(f"expected_cite_id '{cite}' is not of the form loi-90-11-art-<number>")
                elif cite_ids and cite not in cite_ids:
                    warnings.append(f"{tag}: {cite} is not an Article node of the graph; check that its primary source is documented")
            if kind == "combined" and len(cites) < 2:
                err("a combined question needs at least two cite_ids separated by ;")
        if kind == "dated":
            when = r["date"].strip()
            if not valid_iso(when):
                err("date must be an ISO date YYYY-MM-DD")
            elif not (LAW_DATE <= when <= date.today().isoformat()):
                err(f"date must be between {LAW_DATE} (Law 90-11) and today")
        if final:
            if not r["verifier"].strip():
                err("verifier is empty")
            elif r["verifier"].strip().lower() == author.lower():
                err("verifier must be a different person than the author")
            if not valid_iso(r["verified_date"].strip()):
                err("verified_date must be an ISO date")
            if kind == "dated" and r["tracked_by_p3"].strip().lower() not in {"yes", "no", "unknown"}:
                err("tracked_by_p3 must be yes, no or unknown for a dated question")
    return errors, warnings


def file_hash(path: Path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def main() -> int:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--final", action="store_true")
    ap.add_argument("--freeze", action="store_true")
    ap.add_argument("--check-frozen", action="store_true")
    args = ap.parse_args()
    if args.check_frozen:
        if not FROZEN.exists():
            print("not frozen yet")
            return 1
        recorded = re.search(r"sha256: (\w+)", FROZEN.read_text(encoding="utf-8"))
        same = recorded is not None and recorded.group(1) == file_hash(QUESTIONS)
        print("unchanged since the freeze" if same else "CHANGED after the freeze")
        return 0 if same else 1
    header, rows = read_rows(QUESTIONS)
    errors, warnings = validate(header, rows, final=args.final or args.freeze, cite_ids=known_cite_ids(), others=other_questions())
    for w in warnings:
        print("WARNING:", w)
    for e in errors:
        print("TO DO:  ", e)
    counts = {k: [r["answer_type"].strip() for r in rows].count(k) for k in sorted(ANSWER_TYPES)}
    print(f"\n{len(rows)} rows {counts}; {len(errors)} point(s) to fix, {len(warnings)} warning(s)")
    if args.freeze and not errors:
        FROZEN.write_text(f"sha256: {file_hash(QUESTIONS)}\nrows: {len(rows)}\nfrozen on: {date.today().isoformat()}\n", encoding="utf-8")
        print(f"Frozen: {FROZEN}. Commit both files; do not edit the questions afterwards.")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())

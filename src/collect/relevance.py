"""Rule based relevance scores and label sheet generation."""
from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEXT_DIR = ROOT / "data" / "processed" / "texts"
FILTER_CSV = ROOT / "data" / "processed" / "filter_results.csv"
LABEL_CSV = ROOT / "eval" / "filter_labels.csv"
TERMS = ("travailleur", "employeur", "contrat de travail", "relations de travail", "travail", "salaire", "conge", "licenciement", "syndicat", "syndical", "greve")
EXCLUDED = ("portant nomination", "mettant fin aux fonctions", "portant delegation de signature")


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", text).strip()


def score(title: str, raw_text: str) -> tuple[int, list[str]]:
    title_norm, text_norm = normalize(title), normalize(raw_text)
    title_matched = {term for term in TERMS if re.search(rf"\b{re.escape(term)}s?\b", title_norm)}
    whole_matched = {term for term in TERMS if re.search(rf"\b{re.escape(term)}s?\b", text_norm)}
    matched = [term for term in TERMS if term in title_matched or term in whole_matched]
    return 3 * len(title_matched) + len(whole_matched), matched


def reason_for(record: dict, value: int, threshold: int) -> tuple[bool, str]:
    title = normalize(record.get("title", ""))
    if record.get("type") == "autre":
        return False, "type_autre"
    excluded = next((term for term in EXCLUDED if term in title), None)
    if excluded:
        return False, excluded
    if value < threshold:
        return False, "below_threshold"
    return True, "kept"


def records() -> list[dict]:
    return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(TEXT_DIR.glob("*.json"))]


def run_filter(threshold: int) -> list[dict]:
    rows = []
    for record in records():
        value, matched = score(record.get("title", ""), record.get("raw_text", ""))
        kept, reason = reason_for(record, value, threshold)
        rows.append({"text_id": record["text_id"], "type": record.get("type"), "score": value,
                     "matched_terms": ";".join(matched), "kept": str(kept).lower(), "reason": reason})
    FILTER_CSV.parent.mkdir(parents=True, exist_ok=True)
    with FILTER_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["text_id", "type", "score", "matched_terms", "kept", "reason"])
        writer.writeheader(); writer.writerows(rows)
    print(f"Wrote {FILTER_CSV}: {sum(r['kept']=='true' for r in rows)} kept, {sum(r['kept']=='false' for r in rows)} rejected")
    return rows


SHEET_FIELDS = ["text_id", "title", "first_300_chars", "relevant", "sample"]


def _sheet_row(item: dict, sample: str) -> dict:
    return {"text_id": item["text_id"], "title": item.get("title", ""),
            "first_300_chars": item.get("raw_text", "")[:300], "relevant": "", "sample": sample}


def make_label_sheet(count: int, seed: int) -> None:
    """Random draw of `count` texts (sample = random). Never overwrites an existing sheet."""
    import random
    if LABEL_CSV.exists():
        print(f"Refusing to overwrite existing {LABEL_CSV}")
        return
    items = records()
    random.Random(seed).shuffle(items)
    LABEL_CSV.parent.mkdir(parents=True, exist_ok=True)
    with LABEL_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SHEET_FIELDS)
        writer.writeheader()
        for item in items[:count]:
            writer.writerow(_sheet_row(item, "random"))
    print(f"Wrote {LABEL_CSV}: {min(count, len(items))} rows; relevant values are blank")


def add_enriched(issues: list[str], count: int, seed: int) -> None:
    """Append up to `count` texts taken from the chosen issues (sample = enriched); existing labels are kept."""
    import random
    if not LABEL_CSV.exists():
        print(f"{LABEL_CSV} does not exist: make the random sheet first")
        return
    with LABEL_CSV.open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    for row in rows:
        row["sample"] = (row.get("sample") or "random").strip().lower()
    known = {row["text_id"] for row in rows}
    wanted = set(issues)
    pool = [r for r in records() if Path(r.get("pdf_path", "")).stem in wanted and r["text_id"] not in known]
    random.Random(seed).shuffle(pool)
    added = pool[:count]
    rows.extend(_sheet_row(item, "enriched") for item in added)
    with LABEL_CSV.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=SHEET_FIELDS)
        writer.writeheader()
        writer.writerows({k: row.get(k, "") for k in SHEET_FIELDS} for row in rows)
    print(f"Added {len(added)} enriched rows from {sorted(wanted)} ({len(pool)} candidates); sheet now has {len(rows)} rows")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--threshold", type=int, default=3)
    parser.add_argument("--make-label-sheet", type=int)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--add-enriched", nargs="+", metavar="ISSUE",
                        help="issue stems (for example F2026058) whose texts are added as the enriched sample")
    parser.add_argument("--enriched-count", type=int, default=30)
    args = parser.parse_args()
    if args.add_enriched:
        add_enriched(args.add_enriched, args.enriched_count, args.seed)
    elif args.make_label_sheet is not None:
        make_label_sheet(args.make_label_sheet, args.seed)
    else:
        run_filter(args.threshold)


if __name__ == "__main__":
    main()

"""Week 4 (P2): turn the filled Excel review sheet into the committed CSV.

Usage: python -m src.graph.apply_review path/to/graph_edge_review_week4.xlsx
Reads the two tabs (cites, applies) by column position, so a blank header cell does not matter,
and writes data/week4/graph_edge_review_week4.csv. build_graph.py then reads that CSV.
Empty `evidence` on a `cites` row is filled with a fixed sentence pointing to the `context` column.
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from openpyxl import load_workbook

from src.graph.review_edges import COLS, OUT

VERDICTS = {"correct", "incorrect", "not_related", "unsure"}
CITES_EVIDENCE = "sentence in `context` read in the source article: refers to this article of the same law"


def main(xlsx: str, force: bool = False) -> int:
    if OUT.exists() and not force and "reviewer2" in OUT.read_text(encoding="utf-8").splitlines()[0]:
        print("The CSV already holds a second review (reviewer2). Refusing to overwrite it; use --force to override.")
        return 1
    wb = load_workbook(xlsx, data_only=True)
    rows, problems = [], []
    for ws in wb.worksheets:
        for n, r in enumerate(ws.iter_rows(min_row=2, values_only=True), start=2):
            d = {c: ("" if v is None else str(v).strip()) for c, v in zip(COLS, r)}
            if not d["source"]:
                continue
            if d["verdict"] not in VERDICTS:
                problems.append(f"{ws.title} row {n}: verdict '{d['verdict']}' is empty or unknown")
            if d["relation"] == "cites" and not d["evidence"]:
                d["evidence"] = CITES_EVIDENCE
            if not d["evidence"] or not d["reviewer"] or not d["date"]:
                problems.append(f"{ws.title} row {n}: evidence/reviewer/date missing")
            d["date"] = d["date"][:10]
            rows.append(d)
    if problems:
        print("\n".join(problems))
        return 1
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLS)
        w.writeheader()
        w.writerows(sorted(rows, key=lambda r: (r["relation"], r["source"], r["target"])))
    print(f"{len(rows)} reviewed edges written to {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], force="--force" in sys.argv[2:]))

"""Week 5 (P2): second, independent review of the 41 hand-checked `cites` / `applies` edges.

  python -m src.graph.second_review sheet  [out.xlsx]   blank sheet for the 2nd reviewer (P2's verdicts hidden)
  python -m src.graph.second_review adjudicate NAME     where the two reviewers disagree (and verdict2 is not `unsure`), the first
                                                        reviewer takes verdict2 as final; the old verdict is kept in `verdict_initial`
  python -m src.graph.second_review merge  filled.xlsx  writes verdict2/evidence2/reviewer2/date2/agree into
                                                        data/week4/graph_edge_review_week4.csv and prints the
                                                        agreement rate (name, date and rate go in the report)
The second reviewer must be a different person from the first (the `reviewer` column).
"""
from __future__ import annotations

import csv
import sys
from pathlib import Path

from src.graph.review_edges import COLS, OUT

VERDICTS = {"correct", "incorrect", "not_related", "unsure"}
SECOND = ["verdict2", "evidence2", "reviewer2", "date2"]
SHEET_COLS = ["source", "target", "relation", "context", "source_url", "jo_check"] + SECOND


def read_review(path: Path = OUT) -> list[dict]:
    with Path(path).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def make_sheet(out: str, review: Path = OUT) -> int:
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.title = "second review"
    ws.append(SHEET_COLS)
    rows = read_review(review)
    for r in rows:
        ws.append([r.get(c, "") for c in SHEET_COLS[:6]] + ["", "", "", ""])
    for col, w in zip("ABCDEFGHIJ", (30, 26, 10, 70, 45, 22, 14, 40, 12, 12)):
        ws.column_dimensions[col].width = w
    wb.save(out)
    return len(rows)


def merge(xlsx: str, review: Path = OUT) -> dict:
    from openpyxl import load_workbook
    rows = read_review(review)
    wb = load_workbook(xlsx, data_only=True)
    second = {}
    for r in wb.worksheets[0].iter_rows(min_row=2, values_only=True):
        d = {c: ("" if v is None else str(v).strip()) for c, v in zip(SHEET_COLS, r)}
        if d["source"]:
            second[(d["source"], d["target"], d["relation"])] = d
    problems = []
    for r in rows:
        d = second.get((r["source"], r["target"], r["relation"]))
        if not d:
            problems.append(f"missing: {r['source']} -> {r['target']}")
            continue
        if d["verdict2"] not in VERDICTS:
            problems.append(f"bad verdict2 '{d['verdict2']}': {r['source']} -> {r['target']}")
        if not (d["reviewer2"] and d["date2"]):
            problems.append(f"reviewer2/date2 missing: {r['source']} -> {r['target']}")
        elif d["reviewer2"].lower() == r["reviewer"].lower():
            problems.append(f"reviewer2 is the same person as reviewer ({r['reviewer']})")
    if problems:
        return {"ok": False, "problems": problems}
    agree = 0
    disagreements = []
    for r in rows:
        d = second[(r["source"], r["target"], r["relation"])]
        same = d["verdict2"] == r["verdict"]
        agree += same
        if not same:
            disagreements.append((r["source"], r["target"], r["verdict"], d["verdict2"]))
        r.update(verdict2=d["verdict2"], evidence2=d["evidence2"], reviewer2=d["reviewer2"],
                 date2=d["date2"][:10], agree="yes" if same else "no")
    with Path(review).open("w", encoding="utf-8", newline="") as f:
        extra = [k for k in rows[0] if k not in COLS + SECOND + ["agree"]]
        w = csv.DictWriter(f, fieldnames=COLS + SECOND + ["agree"] + extra)
        w.writeheader()
        w.writerows(rows)
    return {"ok": True, "agree": agree, "total": len(rows), "rate": agree / len(rows),
            "reviewer2": rows[0]["reviewer2"], "disagreements": disagreements}


def adjudicate(name: str, date: str, review: Path = OUT) -> int:
    """After a merge: the first reviewer settles each disagreement. Returns the number of corrected rows."""
    rows = read_review(review)
    fields = list(rows[0].keys())
    if "verdict_initial" not in fields:
        fields.insert(fields.index("verdict") + 1, "verdict_initial")
    changed = 0
    for r in rows:
        r.setdefault("verdict_initial", r["verdict"])
        if r.get("agree") == "no" and r["verdict2"] in VERDICTS - {"unsure"}:
            r["verdict_initial"] = r["verdict"]
            r["verdict"] = r["verdict2"]
            r["evidence"] = f"{r['evidence2']} [adjudicated by {name}, {date}; first verdict was `{r['verdict_initial']}`]"
            r["reviewer"], r["date"] = name, date
            changed += 1
    with Path(review).open("w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)
    return changed


def main(argv: list[str]) -> int:
    if len(argv) >= 1 and argv[0] == "sheet":
        out = argv[1] if len(argv) > 1 else "second_review_sheet.xlsx"
        print(f"{make_sheet(out)} edges written to {out}")
        return 0
    if len(argv) == 2 and argv[0] == "merge":
        res = merge(argv[1])
        if not res["ok"]:
            print("\n".join(res["problems"]))
            return 1
        print(f"agreement {res['agree']}/{res['total']} = {res['rate']:.0%} (second reviewer: {res['reviewer2']})")
        for d in res["disagreements"]:
            print("  DISAGREE", d)
        return 0
    if len(argv) >= 2 and argv[0] == "adjudicate":
        date = argv[2] if len(argv) > 2 else __import__("datetime").date.today().isoformat()
        print(f"{adjudicate(argv[1], date)} disagreements settled by {argv[1]} ({date})")
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))

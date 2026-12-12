import csv

from openpyxl import Workbook, load_workbook

from src.graph import apply_review, second_review as sr


def _copy(tmp_path):
    """First-review-only copy (the committed CSV may already hold a second review)."""
    dst = tmp_path / "review.csv"
    with open(sr.OUT, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    with open(dst, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=sr.COLS)
        w.writeheader()
        w.writerows({c: r[c] for c in sr.COLS} for r in rows)
    return dst


def _filled_sheet(tmp_path, review, reviewer="Mohcem", flip=0):
    xlsx = tmp_path / "blank.xlsx"
    sr.make_sheet(str(xlsx), review)
    first = [r["verdict"] for r in csv.DictReader(open(review, encoding="utf-8", newline=""))]
    wb = load_workbook(xlsx)
    ws = wb.active
    for n, row in enumerate(ws.iter_rows(min_row=2), start=0):
        row[6].value = "unsure" if n < flip else first[n]
        row[7].value = "checked"
        row[8].value, row[9].value = reviewer, "2026-12-11"
    out = tmp_path / "filled.xlsx"
    wb.save(out)
    return out


def test_blank_sheet_hides_first_verdicts(tmp_path):
    xlsx = tmp_path / "s.xlsx"
    assert sr.make_sheet(str(xlsx), sr.OUT) == 41
    header = [c.value for c in load_workbook(xlsx).active[1]]
    assert "verdict" not in header and "reviewer" not in header


def test_merge_computes_agreement_and_keeps_old_columns(tmp_path):
    review = _copy(tmp_path)
    res = sr.merge(str(_filled_sheet(tmp_path, review, flip=4)), review)
    assert res["ok"] and res["total"] == 41 and res["agree"] == 37
    rows = list(csv.DictReader(review.open(encoding="utf-8")))
    assert rows[0]["reviewer"].lower() == "ikram"
    assert sum(r["agree"] == "no" for r in rows) == 4
    assert sr.adjudicate("Ikram", "2026-12-11", review) == 0        # `unsure` never overrides the first verdict



def test_same_reviewer_is_refused(tmp_path):
    review = _copy(tmp_path)
    res = sr.merge(str(_filled_sheet(tmp_path, review, reviewer="Ikram")), review)
    assert not res["ok"]


def test_apply_review_does_not_overwrite_second_review(tmp_path, monkeypatch):
    review = _copy(tmp_path)
    sr.merge(str(_filled_sheet(tmp_path, review)), review)
    monkeypatch.setattr(apply_review, "OUT", review)
    assert apply_review.main("whatever.xlsx") == 1

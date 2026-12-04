import csv

from src.graph import build_graph as bg

UNREVIEWED = {"regex_to_check", "portal_listed_unverified"}


def test_every_cites_and_applies_edge_was_reviewed_by_hand():
    g = bg.build_graph()
    rows = [d for _, _, d in g.edges(data=True) if d["relation"] in ("cites", "applies")]
    assert len(rows) == 41
    assert not [d for d in rows if d["status"] in UNREVIEWED]
    assert all("Ikram" in d["provision"] or "ikram" in d["provision"].lower() for d in rows)


def test_review_csv_has_41_rows_with_verdicts():
    with open(bg.REVIEW_PATH, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 41
    assert {r["verdict"] for r in rows} <= {"correct", "incorrect", "not_related", "unsure"}

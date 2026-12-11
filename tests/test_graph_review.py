import csv

from src.graph import build_graph as bg

UNREVIEWED = {"regex_to_check", "portal_listed_unverified"}


def test_reviewed_edges_remain_verified_and_new_73_4_citation_is_pending():
    g = bg.build_graph()
    rows = [
        (source, target, data)
        for source, target, data in g.edges(data=True)
        if data["relation"] in ("cites", "applies")
    ]
    reviewed = [data for _, _, data in rows if data["status"] not in UNREVIEWED]
    pending = [(source, target, data) for source, target, data in rows if data["status"] in UNREVIEWED]

    assert len(reviewed) == 41
    assert all("Ikram" in d["provision"] or "ikram" in d["provision"].lower() for d in reviewed)
    assert len(pending) == 1
    source, target, data = pending[0]
    assert (source, target, data["status"]) == (
        "article:loi-90-11-art-73-4",
        "article:loi-90-11-art-73",
        "regex_to_check",
    )
    assert data["source_url"].endswith("F1996043.pdf#page=7")


def test_review_csv_has_41_rows_with_verdicts():
    with open(bg.REVIEW_PATH, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 41
    assert {r["verdict"] for r in rows} <= {"correct", "incorrect", "not_related", "unsure"}

"""P3 legal boundaries and P4 evidence on a database rebuilt from real sources."""
import sqlite3
from contextlib import closing

import pytest

from src.search import search_service
from src.search.evidence_verifier import verify_candidate
from src.versions import rules, versions
from src.versions.load_versions import load
from src.versions.rebuild_db import rebuild

LAW = "loi-90-11"
ORD = "ordonnance-97-03"


@pytest.fixture
def corpus(tmp_path, monkeypatch):
    chunks = tmp_path / "chunks.jsonl"
    db = rebuild(tmp_path / "qanun.db", chunks)
    monkeypatch.setattr(versions, "DEFAULT_DB_PATH", db)
    monkeypatch.setattr(search_service, "DB", db)
    monkeypatch.setattr(search_service, "CHUNKS_JSONL", chunks)
    monkeypatch.setattr(search_service, "_DOCS", None)
    return db


def candidates(owner, number, day):
    docs = search_service._versioned_documents(search_service.load_documents(), day)
    return [doc for doc in docs if (doc["text_id"], doc["number"]) == (owner, number)]


@pytest.mark.parametrize("owner,number,previous,start,page,paragraphs", [
    (LAW, "15", "1990-04-26", "1990-04-27", "490", 3),
    (LAW, "68", "1990-04-26", "1990-04-27", "493", 3),
    (ORD, "2", "1997-03-11", "1997-03-12", "7", 2),
])
def test_documented_initial_version(corpus, owner, number, previous, start, page, paragraphs):
    assert versions.get_version(owner, number, previous) is None
    assert rules.article_facts(owner, number, previous)["status"] == "not_yet_existing"
    row, = versions.list_versions(owner, number)
    assert row["valid_from"] == start and row["valid_to"] is None
    with closing(sqlite3.connect(corpus)) as db:
        article = db.execute("SELECT content FROM articles WHERE text_id=? AND number=?", (owner, number)).fetchone()
        assert article == (row["content"],)
    for day in (start, None):
        docs = candidates(owner, number, day)
        assert len(row["paragraphs"]) == paragraphs
        assert "\n".join(d["text"] for d in docs) == row["content"]
        for doc in docs:
            result = verify_candidate(doc, day)
            assert result["status"] == "source_backed" and result["eligible_for_grounding"]
            assert result["citations"][0]["printed_page"] == page
            assert result["citations"][0]["source_url"] == row["source_url"]
        assert verify_candidate(docs[0], previous)["reason"] == "not_yet_existing"
    if owner == ORD:
        assert versions.get_version(LAW, "2", start) is None
        assert rules.article_facts(ORD, number, start)["citations"][1]["provision"] == "Art. 9"


def test_repeal_matches_article_and_p4(corpus):
    before = "1994-06-02"
    doc = candidates(LAW, "72", before)[0]
    assert versions.get_version(LAW, "72", before)["version_id"] == doc["version_id"]
    assert rules.article_facts(LAW, "72", before)["status"] == "in_force"
    assert verify_candidate(doc, before)["status"] == "source_backed"
    for day in ("1994-06-03", "1994-06-04", None):
        assert versions.get_version(LAW, "72", day) is None
        assert not candidates(LAW, "72", day)
        result = verify_candidate(doc, day)
        assert not result["eligible_for_grounding"] and result["reason"] == "repealed"
        assert any((s["text_id"], s["provision"], s["printed_page"]) ==
                   ("decret-legislatif-94-09", "Art. 35", "6") for s in result["citations"])
    with closing(sqlite3.connect(corpus)) as db:
        assert db.execute("SELECT status,valid_to FROM articles WHERE article_id=?",
                          (doc["article_id"],)).fetchone() == ("repealed", before)


def test_restored_article_versions_and_reload(corpus):
    def snapshot():
        with closing(sqlite3.connect(corpus)) as db:
            return db.execute("SELECT * FROM versions ORDER BY version_id").fetchall()
    before = snapshot()
    load(corpus)
    assert snapshot() == before
    rows = versions.list_versions(LAW, "73-4")
    assert [(v["version_id"], v["valid_from"], v["valid_to"]) for v in rows] == [
        (18, "1991-12-27", "1996-07-11"), (12, "1996-07-12", None)]
    with closing(sqlite3.connect(corpus)) as db:
        assert db.execute("SELECT a.content, COUNT(c.chunk_id) FROM articles a JOIN chunks c "
                          "USING(article_id) WHERE a.article_id=?", (rows[1]["article_id"],)).fetchone() == (rows[1]["content"], 1)
    assert versions.get_version(LAW, "73-4", "1991-12-26") is None
    for day, vid, page in [("1991-12-27", 18, "2168"), ("1996-07-11", 18, "2168"),
                            ("1996-07-12", 12, "7"), (None, 12, "7")]:
        doc = candidates(LAW, "73-4", day)[0]
        assert doc["article_id"] == "loi-90-11-art-73-4" and doc["version_id"] == vid
        result = verify_candidate(doc, day)
        assert result["status"] == "source_backed" and result["citations"][0]["printed_page"] == page


def test_modified_wording_loses_documentary_approval(corpus):
    doc = candidates(LAW, "15", None)[0]
    with closing(sqlite3.connect(corpus)) as db, db:
        db.execute("UPDATE versions SET content=content || ' X' WHERE version_id=?", (doc["version_id"],))
    result = verify_candidate(doc)
    assert not result["eligible_for_grounding"]
    assert result["reason"] == "changed_since_documentary_review"


def test_loader_preserves_conflicting_local_history(corpus):
    with closing(sqlite3.connect(corpus)) as db, db:
        db.execute("UPDATE versions SET article_id='loi-90-11-art-4', article_number='4' WHERE version_id=55")
    with pytest.raises(ValueError, match="already belongs"):
        load(corpus)
    assert versions.list_versions(LAW, "4")[0]["version_id"] == 55

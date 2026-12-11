import sqlite3
from pathlib import Path

import src.search.search_service as service
import src.versions.versions as versions


def test_multitext_real_sqlite_integration(tmp_path, monkeypatch):

    db = tmp_path / "integration.db"

    schema = Path("src/common/schema.sql").read_text(
        encoding="utf-8"
    )

    with sqlite3.connect(db) as con:
        con.executescript(schema)

        con.executemany(
            """
            INSERT INTO texts
            (text_id, type, number, rank_level)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("test-law-a", "loi", "A", 2),
                ("test-law-b", "ordonnance", "B", 2),
            ]
        )

        con.executemany(
            """
            INSERT INTO versions (
                version_id,
                text_id,
                article_number,
                article_id,
                version_number,
                content,
                valid_from,
                valid_to,
                status,
                repeal_date
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            [
                (
                    1, "test-law-a", "2",
                    "test-law-a-art-2", 1,
                    "Document synthetique sur la formation.",
                    "2000-01-01", "2010-12-31",
                    "repealed", "2011-01-01"
                ),
                (
                    2, "test-law-b", "2",
                    "test-law-b-art-2", 1,
                    "Document synthetique sur les orchidees.",
                    "2011-01-01", None,
                    "in_force", None
                ),
            ]
        )

    monkeypatch.setattr(service, "DB", db)

    monkeypatch.setattr(
        versions, "DEFAULT_DB_PATH", db
    )

    monkeypatch.setattr(
        service, "load_documents", lambda: []
    )

    monkeypatch.setenv(
        "JURIDEAZOR_SEARCH_METHOD", "bm25"
    )

    old = service._versioned_documents(
        [], "2005-01-01"
    )

    new = service._versioned_documents(
        [], "2020-01-01"
    )

    assert {d["cite_id"] for d in old} == {
        "test-law-a-art-2"
    }

    assert {d["cite_id"] for d in new} == {
        "test-law-b-art-2"
    }

    assert service._versioned_documents(
        [], "1999-01-01"
    ) == []

    results = service.search(
        "orchidees",
        date="2020-01-01",
        k=5
    )

    assert results
    assert results[0]["cite_id"] == "test-law-b-art-2"
    assert results[0]["text_id"] == "test-law-b"
    assert results[0]["version_id"] == 2
    assert results[0]["version_record_available"] is True
    assert results[0]["version_verified"] is False

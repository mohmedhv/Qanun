import sqlite3
import src.search.search_service as service


def test_multiple_legal_texts_with_same_article_number(
    tmp_path, monkeypatch
):
    db = tmp_path / "test.db"

    with sqlite3.connect(db) as con:
        con.execute(
            "CREATE TABLE versions "
            "(text_id TEXT, article_number TEXT)"
        )

        con.executemany(
            "INSERT INTO versions VALUES (?, ?)",
            [
                ("loi-90-11", "2"),
                ("test-ordonnance", "2"),
                ("test-ordonnance", "3"),
            ]
        )

    monkeypatch.setattr(service, "DB", db)

    base = [
        {
            "text_id": "loi-90-11",
            "number": "2",
            "article_id": "loi-90-11-art-2",
            "cite_id": "loi-90-11-art-2",
            "context": "Law context",
        },
        {
            "text_id": "test-ordonnance",
            "number": "2",
            "article_id": "test-ordonnance-art-2",
            "cite_id": "test-ordonnance-art-2",
            "context": "Ordinance context",
        }
    ]

    version_ids = {
        ("loi-90-11", "2"): 101,
        ("test-ordonnance", "2"): 102,
        ("test-ordonnance", "3"): 103,
    }

    def fake_get_version(text_id, number, date=None):
        assert date == "2020-01-01"

        return {
            "version_id": version_ids[(text_id, number)],
            "text_id": text_id,
            "article_id": f"{text_id}-art-{number}",
            "content": f"Content of {text_id} article {number}",
            "valid_from": "2010-01-01",
            "valid_to": None,
            "status": "in_force",
        }

    monkeypatch.setattr(
        service,
        "_version_module",
        lambda: (fake_get_version, None)
    )

    results = service._versioned_documents(
        base,
        "2020-01-01"
    )

    docs = {
        d["cite_id"]: d
        for d in results
    }

    assert set(docs) == {
        "loi-90-11-art-2",
        "test-ordonnance-art-2",
        "test-ordonnance-art-3",
    }

    assert docs["loi-90-11-art-2"]["context"] == "Law context"

    assert (
        docs["test-ordonnance-art-2"]["context"]
        == "Ordinance context"
    )

    assert (
        docs["test-ordonnance-art-3"]["text_id"]
        == "test-ordonnance"
    )

    assert len({
        d["chunk_id"] for d in results
    }) == 3

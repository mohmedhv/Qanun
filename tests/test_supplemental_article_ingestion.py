import json
import sqlite3

from src.search import search_service
from src.versions.rebuild_db import rebuild
from src.versions import versions as versions_module


def test_rebuild_exports_supplemental_articles_for_p4(tmp_path, monkeypatch):
    database = tmp_path / "rebuilt.db"
    chunk_export = tmp_path / "chunks.jsonl"
    rebuild(database, chunks_output=chunk_export)

    with sqlite3.connect(database) as connection:
        article2 = connection.execute(
            "SELECT article_id,text_id,number,content,source_url,printed_pages "
            "FROM articles WHERE article_id='ordonnance-97-03-art-2'"
        ).fetchone()
        article734 = connection.execute(
            "SELECT article_id,text_id,number,content,source_url,printed_pages "
            "FROM articles WHERE article_id='loi-90-11-art-73-4'"
        ).fetchone()
        current_version = connection.execute(
            "SELECT content,source_url,valid_from FROM versions "
            "WHERE text_id='loi-90-11' AND article_number='73-4' AND version_number=2"
        ).fetchone()
        chunks = connection.execute(
            "SELECT article_id,source_url,printed_pages FROM chunks "
            "WHERE article_id IN ('ordonnance-97-03-art-2','loi-90-11-art-73-4') "
            "ORDER BY article_id"
        ).fetchall()
        assert connection.execute("PRAGMA integrity_check").fetchone() == ("ok",)

    assert article2 == (
        "ordonnance-97-03-art-2", "ordonnance-97-03", "2",
        "La durée légale hebdomadaire du travail est fixée à quarante (40) heures "
        "dans les conditions normales de travail.\n"
        "Elle est répartie au minimum sur cinq (5) jours ouvrables.",
        "https://www.joradp.dz/FTP/Jo-Francais/1997/F1997003.pdf#page=7", "7",
    )
    assert article734[:3] == ("loi-90-11-art-73-4", "loi-90-11", "73-4")
    assert article734[3] == current_version[0]
    assert article734[4:] == (
        "https://www.joradp.dz/FTP/Jo-Francais/1996/F1996043.pdf#page=7", "7",
    )
    assert current_version[1:] == (
        "https://www.joradp.dz/FTP/Jo-Francais/1996/F1996043.pdf#page=7", "1996-07-12",
    )
    assert chunks == [
        ("loi-90-11-art-73-4", article734[4], "7"),
        ("ordonnance-97-03-art-2", article2[4], "7"),
    ]

    exported = [json.loads(line) for line in chunk_export.read_text(encoding="utf-8").splitlines()]
    assert {row["article_id"] for row in exported} >= {
        "ordonnance-97-03-art-2", "loi-90-11-art-73-4",
    }
    for article_id in ("ordonnance-97-03-art-2", "loi-90-11-art-73-4"):
        row = next(item for item in exported if item["article_id"] == article_id)
        assert row["printed_pages"] == "7"
        assert row["source_url"].endswith("#page=7")

    monkeypatch.setattr(search_service, "DB", database)
    monkeypatch.setattr(search_service, "CHUNKS_JSONL", chunk_export)
    monkeypatch.setattr(search_service, "CHUNKS_JSON", tmp_path / "unused-fallback.json")
    monkeypatch.setattr(search_service, "_DOCS", None)
    monkeypatch.setattr(search_service, "_BM25", None)
    monkeypatch.setattr(versions_module, "DEFAULT_DB_PATH", database)
    monkeypatch.setenv("JURIDEAZOR_SEARCH_METHOD", "bm25")

    duration_hits = search_service.search(
        "durée légale hebdomadaire quarante heures cinq jours ouvrables", k=10
    )
    assert any(hit["article_id"] == "ordonnance-97-03-art-2" for hit in duration_hits)
    duration_hit = next(hit for hit in duration_hits if hit["article_id"] == "ordonnance-97-03-art-2")
    assert duration_hit["text_id"] == "ordonnance-97-03"
    assert duration_hit["source_url"].endswith("#page=7")
    assert duration_hit["printed_pages"] == "7"

    dismissal_hits = search_service.search(
        "licenciement procédures compensation pécuniaire six mois tribunal", k=10
    )
    assert any(hit["article_id"] == "loi-90-11-art-73-4" for hit in dismissal_hits)
    dismissal_hit = next(hit for hit in dismissal_hits if hit["article_id"] == "loi-90-11-art-73-4")
    assert dismissal_hit["source_url"].endswith("F1996043.pdf#page=7")
    assert dismissal_hit["printed_pages"] == "7"

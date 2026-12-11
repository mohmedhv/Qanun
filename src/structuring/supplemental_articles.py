"""Load curated article text that is absent from the original-law splitter output.

The source manifest contains verbatim provisions from later official Journal
Officiel issues. P3's version seed remains the source of legal version dates;
this loader only creates searchable article records and their provenance.
"""
import argparse
import json
import sqlite3
from contextlib import closing
from pathlib import Path

from src.common.init_db import init_db

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "data/interim/supplemental_articles.json"
DEFAULT_DB = ROOT / "data/db/qanun.db"


def read_sources(path=SOURCE):
    records = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(records, list):
        raise ValueError("Supplemental article source must be a JSON list")
    seen = set()
    for record in records:
        required = {
            "article_id", "text_id", "number", "sort_key", "suffix",
            "parent_article_number", "paragraphs", "source_url", "printed_pages",
        }
        missing = required - record.keys()
        if missing:
            raise ValueError(f"Supplemental article missing fields: {sorted(missing)}")
        article_id = record["article_id"]
        expected_id = f"{record['text_id']}-art-{record['number'].replace(' ', '-')}"
        if article_id != expected_id:
            raise ValueError(f"{article_id}: expected stable article id {expected_id}")
        if article_id in seen:
            raise ValueError(f"Duplicate supplemental article id: {article_id}")
        seen.add(article_id)
        if not isinstance(record["paragraphs"], list) or not record["paragraphs"]:
            raise ValueError(f"{article_id}: paragraphs must be a non-empty list")
        if any(not isinstance(p, str) or not p.strip() for p in record["paragraphs"]):
            raise ValueError(f"{article_id}: paragraphs must contain non-empty strings")
        if not record["source_url"].startswith("https://www.joradp.dz/"):
            raise ValueError(f"{article_id}: source must be an official JORADP URL")
        if "#page=" not in record["source_url"] or not record["printed_pages"]:
            raise ValueError(f"{article_id}: source URL and printed page are required")
    return records


def load(db_path=DEFAULT_DB, source_path=SOURCE):
    """Upsert supplemental article rows into a database after its texts load."""
    db_path = Path(db_path)
    init_db(db_path)
    records = read_sources(source_path)
    with closing(sqlite3.connect(db_path)) as connection, connection:
        connection.execute("PRAGMA foreign_keys=ON")
        for record in records:
            if not connection.execute(
                "SELECT 1 FROM texts WHERE text_id = ?", (record["text_id"],)
            ).fetchone():
                raise ValueError(
                    f"{record['article_id']}: text {record['text_id']} must be loaded first"
                )
            parent = None
            if record["parent_article_number"]:
                parent = connection.execute(
                    "SELECT parent_title,parent_chapter,parent_section FROM articles "
                    "WHERE text_id=? AND number=?",
                    (record["text_id"], record["parent_article_number"]),
                ).fetchone()
                if parent is None:
                    raise ValueError(
                        f"{record['article_id']}: parent article "
                        f"{record['parent_article_number']} was not loaded"
                    )
            else:
                parent = (None, None, None)

            content = "\n".join(record["paragraphs"])
            connection.execute(
                "INSERT INTO articles "
                "(article_id,text_id,number,sort_key,suffix,parent_title,parent_chapter,"
                "parent_section,content,paragraphs,source_url,printed_pages) "
                "VALUES (?,?,?,?,?,?,?,?,?,?,?,?) "
                "ON CONFLICT(article_id) DO UPDATE SET "
                "text_id=excluded.text_id, number=excluded.number, sort_key=excluded.sort_key, "
                "suffix=excluded.suffix, parent_title=excluded.parent_title, "
                "parent_chapter=excluded.parent_chapter, parent_section=excluded.parent_section, "
                "content=excluded.content, paragraphs=excluded.paragraphs, "
                "source_url=excluded.source_url, printed_pages=excluded.printed_pages",
                (
                    record["article_id"], record["text_id"], record["number"],
                    record["sort_key"], record["suffix"], parent[0], parent[1], parent[2],
                    content, json.dumps(record["paragraphs"], ensure_ascii=False),
                    record["source_url"], record["printed_pages"],
                ),
            )
    return len(records)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", type=Path, default=DEFAULT_DB)
    parser.add_argument("--source", type=Path, default=SOURCE)
    args = parser.parse_args()
    print(f"Loaded {load(args.db, args.source)} supplemental article records into {args.db}")

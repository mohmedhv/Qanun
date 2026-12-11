# Article ingestion recovery

## Diagnosis

`src/structuring/build_db.py` reads only `data/interim/articles.json`, which contains the 158 numbered articles from the original 1990 law. The splitter is deliberately sequential and does not construct consolidated articles from later amendments. P3's loader adds amendment text records, relations, and version rows separately; the schema does not require a matching `articles` row for every `versions.article_id`, so version metadata can exist without searchable article text.

`src/structuring/chunks.py` previously read only `articles` and wrote SQLite chunks. P4 reads `data/processed/chunks.jsonl` when present, otherwise it falls back to the preserved P2 snapshot `data/interim/chunks.json`. Therefore adding an article to SQLite alone would still leave P4 searching a corpus without it.

## P1 source and rebuild

`data/interim/supplemental_articles.json` is the source of record for article text not emitted by the original-law splitter. It contains:

| Article ID | Text | Official source | Printed page |
|---|---|---|---:|
| `ordonnance-97-03-art-2` | Article 2's 40-hour week rule | [JO 3/1997, Ordonnance 97-03](https://www.joradp.dz/FTP/Jo-Francais/1997/F1997003.pdf#page=7) | 7 |
| `loi-90-11-art-73-4` | The current wording of Article 73-4, as amended by Article 9 of Ordonnance 96-21 | [JO 43/1996, Ordonnance 96-21](https://www.joradp.dz/FTP/Jo-Francais/1996/F1996043.pdf#page=7) | 7 |

The supplementary loader validates stable article IDs, source URLs, printed pages, and any parent article. It runs after P3 has loaded the referenced text records and before chunks are generated. The chunk builder writes both the database table and `data/processed/chunks.jsonl`, including each article's `text_id`, number, source URL, and printed page. It leaves the P2 snapshot and frozen P4 evaluation data untouched.

Rebuild the database and P4 search corpus with:

```powershell
python -m src.versions.rebuild_db
```

This builds a temporary database from the source files, checks all loaders, then replaces `data/db/qanun.db` and exports `data/processed/chunks.jsonl`. It does not rely on direct SQLite edits.

## P3 handoff

No P3 version records were changed for this P1 ingestion fix. The existing seed already links both Article 73-4 versions to `loi-90-11-art-73-4`:

- Version 1: `1991-12-27` through `1996-07-11`, added by `loi-91-29`, source page 2168 (the cited PDF range covers printed pages 2167–2168).
- Version 2: from `1996-07-12`, modified by `ordonnance-96-21`, printed page 7.

P3 should confirm those intervals, their article ID, and the printed-page metadata against its version source. For Ordonnance 97-03 Article 2, Article 9 makes the ordonnance effective two months after its 12 January 1997 publication; P3 should decide whether that effective date belongs in its version timeline. The ingestion source carries the provision text and page, not a replacement P3 timeline.

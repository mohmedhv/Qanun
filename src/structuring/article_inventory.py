"""Validate original and supplemental records without conflating article numbers across texts."""
import json
from pathlib import Path
from .supplemental_articles import read_sources

ROOT = Path(__file__).resolve().parents[2]

def check_inventory(con):
    original = json.loads((ROOT / "data/interim/articles.json").read_text(encoding="utf-8"))
    supplemental = read_sources()
    expected = {f"loi-90-11-art-{a['number'].replace(' ', '-')}": ("loi-90-11", a["number"], a["content"]) for a in original}
    if len(original) != 158 or set(a["number"] for a in original) != {str(n) for n in range(1, 159)}:
        return ["Original manifest must contain exactly articles 1 through 158"], len(original), len(supplemental)
    errors = []
    for a in supplemental:
        if a["article_id"] in expected:
            errors.append("Supplement overlaps original: " + a["article_id"])
        expected[a["article_id"]] = (a["text_id"], a["number"], "\n".join(a["paragraphs"]))
    actual = {row[0]: tuple(row[1:]) for row in con.execute("SELECT article_id,text_id,number,content FROM articles")}
    for aid in sorted(expected.keys()-actual.keys()): errors.append("Missing article: " + aid)
    for aid in sorted(actual.keys()-expected.keys()): errors.append("Unexpected article: " + aid)
    for aid in sorted(expected.keys() & actual.keys()):
        if expected[aid] != actual[aid]: errors.append("Article identity/content differs from source manifest: " + aid)
    for a in supplemental:
        row = con.execute("SELECT source_url,printed_pages FROM articles WHERE article_id=?", (a["article_id"],)).fetchone()
        if row is not None and tuple(row) != (a["source_url"], a["printed_pages"]):
            errors.append("Supplement source mismatch: " + a["article_id"])
    return errors, len(original), len(supplemental)

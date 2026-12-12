"""Load P3 into the shared P2 database in one transaction."""
import csv
import sqlite3
from contextlib import closing
from pathlib import Path

from src.common.init_db import init_db
import json

ROOT = Path(__file__).resolve().parents[2]
SEED = ROOT / "data/version_seed/p3_seed.json"
INITIAL_SOURCES = ROOT / "data/version_seed/verified_initial_versions.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def initial_version(source):
    """Build the first wording of a provision from its checked official source."""
    owner, number = source["text_id"], source["article_number"]
    paragraphs = source["paragraphs"]
    return dict(version_id=source["version_id"], text_id=owner, article_number=number,
                article_id=f"{owner}-art-{number.replace(' ', '-')}", version_number=1,
                content="\n".join(paragraphs), paragraphs=json.dumps(paragraphs, ensure_ascii=False),
                valid_from=source["valid_from"], valid_to=None, status="in_force",
                repeal_date=None, repealing_text_id=None, modifying_text_id=owner,
                source_url=source["source_url"], verification_status="verifie_jo_officiel")


def relation_records(seed):
    """Retain Week 2 relation IDs and classify each inventoried amendment."""
    actions = {"insert": "adds", "repeal": "repeals", "modify": "modifies",
               "complete": "modifies", "term_substitution": "modifies"}
    operations = {
        (a["modifying_text_id"], "loi-90-11-art-" + a["target_article"].replace(" ", "-")): actions[a["action"]]
        for a in read(ROOT / "data/interim/amendments.json")
    }
    return [dict(row, type=operations.get((row["source_id"], row["target_id"]), row["type"]))
            for row in seed["relations"]]
from .versions import DEFAULT_DB_PATH, LEGAL_HIERARCHY


STATUS = {
    "VERIFIED_OFFICIAL_JO": "verifie_jo_officiel",
    "VERIFIED_PUBLISHED_JO_COPY": "verifie_copie_publiee",
    "A_VERIFIER_SOURCE_OFFICIELLE": "a_verifier",
}


def verification_rows():
    inventory = read(ROOT / "data/interim/amendments.json")
    index = {(a["date_signed"], a["target_article"], a["amending_article"]): a for a in inventory}
    if len(index) != len(inventory):
        raise ValueError("Duplicate inventory key")
    result = []
    with (ROOT / "P3_Modified_Articles.csv").open(encoding="utf-8-sig", newline="") as f:
        for number, row in enumerate(csv.DictReader(f), 1):
            key = row["amending_text_date"], row["law_90_11_article"], row["amending_text_article"]
            a = index.pop(key)
            result.append(dict(modifying_text_id=a["modifying_text_id"], target_article=key[1],
                               provision=key[2], csv_row=number, original_status=row["original_status"],
                               csv_status=row["verification_status"], verification_status=STATUS[row["verification_status"]],
                               source_url=row["source_url"],
                               source_page=row["pdf_page"], verification_note=row["verification_note"],
                               needs_textual_review=int(a["needs_review"])))
    if index:
        raise ValueError(f"Missing verification rows for {list(index)}")
    return result


def upsert(con, table, rows, key):
    fields = list(rows[0])
    updates = ", ".join(f"{name}=excluded.{name}" for name in fields if name not in key)
    sql = (f"INSERT INTO {table} ({','.join(fields)}) VALUES ({','.join(':'+f for f in fields)}) "
           f"ON CONFLICT ({','.join(key)}) DO UPDATE SET {updates}")
    con.executemany(sql, rows)


def load(db=DEFAULT_DB_PATH):
    seed = read(SEED)
    records = verification_rows()
    statuses = {(r["modifying_text_id"], r["target_article"]): r["verification_status"] for r in records}
    for v in seed["versions"]:
        if v["text_id"] == "loi-90-11":
            v["verification_status"] = statuses.get(
                (v["modifying_text_id"], v["article_number"]), v.get("verification_status"))
    seed["versions"].extend(initial_version(row) for row in read(INITIAL_SOURCES))
    texts = [dict(t, rank_level=LEGAL_HIERARCHY[t["type"]]) for t in seed["texts"] if t["text_id"] != "loi-90-11"]
    if not Path(db).is_file():
        raise FileNotFoundError("Build the article database before running the P3 loader")
    init_db(db)
    with closing(sqlite3.connect(Path(db).resolve().as_uri()+"?mode=rw", uri=True)) as con, con:
        con.execute("PRAGMA foreign_keys=ON")
        upsert(con, "texts", texts, ["text_id"])
        upsert(con, "relations", relation_records(seed), ["relation_id"])
        identities = dict(con.execute("SELECT version_id, article_id FROM versions"))
        for version in seed["versions"]:
            vid, article = version["version_id"], version["article_id"]
            if identities.setdefault(vid, article) != article:
                raise ValueError(f"Version {vid} already belongs to another article")
        upsert(con, "versions", seed["versions"], ["version_id"])
        upsert(con, "amendment_verification", records, ["modifying_text_id", "target_article", "provision"])
        # The base article loader sets a default status. Keep the terminal
        # repeal visible in that table as well as in the historical timeline.
        con.execute("""
            UPDATE articles AS a SET status='repealed', valid_to=v.valid_to
            FROM versions AS v
            WHERE v.article_id=a.article_id AND v.text_id=a.text_id
              AND v.article_number=a.number AND v.status='repealed'
              AND v.repeal_date <= date('now')
              AND NOT EXISTS (
                  SELECT 1 FROM versions AS later WHERE later.article_id=v.article_id
                    AND later.valid_from > v.valid_from AND later.valid_from <= date('now')
              )
        """)
    print(f"Loaded {len(records)} linked amendment verification rows")


if __name__ == "__main__":
    load()

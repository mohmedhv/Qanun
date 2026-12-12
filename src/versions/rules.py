"""Week 4 decisions for identified corpus provisions and explicit norm conflicts."""
import csv
import hashlib
import json
from pathlib import Path
from contextlib import closing
from datetime import date

from . import versions

REFUSAL = "Je ne trouve pas de règle dans le corpus."
INTERPRETATION = "interprétation de l’administration"
# Printed pages in JO 17/1990 for original versions outside the 19-row ledger.
# The first PDF page is printed page 487.
ORIGINAL_PAGES = {"12": 489, "22": 490, "23": 490, "24": 490, "25": 490,
                  "26": 490, "72": 494, "73": 494, "87": 495}


def _refuse(facts, reason):
    facts.update(status="refused", reason=reason, decision=REFUSAL)
    return facts


def unsupported_request():
    return _refuse(dict(kind="unsupported", citations=[]), "no_identified_corpus_evidence")


def _reviewed_wording(row, instrument):
    """Match the reviewed article, version, interval and exact stored text."""
    if row["version_number"] == 1:
        from .load_versions import INITIAL_SOURCES, initial_version, read
        for source in read(INITIAL_SOURCES):
            if (row["text_id"], row["article_number"]) != (source["text_id"], source["article_number"]):
                continue
            approved = initial_version(source)
            if (any(row[k] != approved[k] for k in approved if k != "paragraphs")
                    or row["paragraphs"] != source["paragraphs"]):
                return {"status": "review_outdated", "quote": False, "citations": []}
            wording = dict(text_id=instrument, provision="Art. " + row["article_number"],
                           printed_page=source["printed_page"], source_url=source["source_url"])
            return dict(status="VERIFIED", quote=True, citations=[wording, source["commencement"]])
    if row["text_id"] != "loi-90-11":
        return None
    path = Path(__file__).resolve().parents[2] / "data/week4/wording_review.csv"
    # Review sheets may be saved by Excel with a UTF-8 BOM; strip it so the
    # first DictReader key remains `article` and the review still applies.
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for item in csv.DictReader(stream):
            ids = item["version_ids"].split(",")
            version_id = str(row["version_id"])
            if item["article"] != row["article_number"] or version_id not in ids:
                continue
            index = ids.index(version_id)
            earlier = index == 0 and len(ids) > 1
            source = item["earlier_text"] if earlier else item["amending_text"]
            interval = row["valid_from"] + "/" + (row["valid_to"] or "open")
            digest = hashlib.sha256((row["content"] or "").encode()).hexdigest()
            exact = (source == instrument and interval == item["intervals"].split("|")[index]
                     and digest == item["wording_sha256"].split("|")[index])
            if not exact:
                return {"status": "review_outdated", "quote": False, "citations": []}
            original = dict(text_id=item["earlier_text"], provision="Art. " + item["article"],
                            printed_page=item["earlier_pages"], source_url=item["earlier_url"])
            amendment = dict(text_id=item["amending_text"], provision=item["provision"],
                             printed_page=item["amendment_pages"], source_url=item["amendment_url"])
            citations = [original] if earlier else [amendment]
            if not earlier and original["text_id"] != amendment["text_id"]:
                citations.append(original)
            return dict(status=item["documentary_status"],
                        quote=version_id not in item["withhold_verbatim_ids"].split(","),
                        citations=citations)
    return None


def _text(db, text_id):
    row = db.execute(
        "SELECT text_id, type, rank_level, date_signed, jo_date, source_url FROM texts WHERE text_id = ?",
        (text_id,),
    ).fetchone()
    return dict(row) if row and row["source_url"] else None


def _citation(db, row, instrument, *, repeal=False):
    number = row["article_number"]
    if not repeal and row["text_id"] == instrument == "loi-90-11" and number in ORIGINAL_PAGES:
        page = ORIGINAL_PAGES[number]
        return [dict(text_id=instrument, provision="Art. " + number, printed_page=str(page),
                     source_url=f"https://www.joradp.dz/FTP/Jo-Francais/1990/F1990017.pdf#page={page - 486}")]
    # Amendment targets in this ledger belong exclusively to Law 90-11.
    if row["text_id"] == "loi-90-11" and instrument:
        reference = db.execute(
            """SELECT modifying_text_id AS text_id, provision, source_page AS printed_page,
                      source_url FROM amendment_verification
               WHERE target_article = ? AND modifying_text_id = ?
                 AND verification_status = 'verifie_jo_officiel' ORDER BY csv_row""",
            (row["article_number"], instrument),
        ).fetchall()
        if reference:
            citations = [dict(r) for r in reference if r["source_url"]]
            for source in citations:
                if (source["text_id"], source["provision"], source["printed_page"]) == ("loi-91-29", "Art. 2", "2167"):
                    source["source_url"] = source["source_url"].split("#")[0] + "#page=4"
            if repeal and citations:
                # The ledger cites the repealing provision. Some timelines also
                # cite a separate provision that delays entry into force.
                evidence = Path(__file__).resolve().parents[2] / "data/version_seed/p3_week3_evidence.json"
                for record in json.loads(evidence.read_text(encoding="utf-8")):
                    if (record.get("version_id") == row["version_id"]
                            and record.get("article_number") == row["article_number"]
                            and record.get("repeal_source_url") == citations[0]["source_url"]):
                        for provision in record.get("repeal_provisions", []):
                            citation = dict(text_id=instrument, provision=provision,
                                            printed_page=str(record["repeal_printed_page"]),
                                            source_url=record["repeal_source_url"])
                            if citation not in citations:
                                citations.append(citation)
            return citations
    if repeal:
        return []
    url = row["source_url"]
    return [dict(text_id=instrument or row["text_id"], provision=None, source_url=url)] if url else []


def article_facts(text_id, article_number, on_date=None):
    """Use the P3 timeline. Dates before its first row are scoped to corpus coverage."""
    day = date.fromisoformat(on_date).isoformat() if on_date is not None else date.today().isoformat()
    number = str(article_number).strip()
    facts = dict(kind="version", text_id=text_id, article_number=number, as_of=day,
                 article_id=None, temporal_status=None, version=None, valid_from=None, valid_to=None, repeal_date=None, citations=[])
    history = versions.list_versions(text_id, number)
    if not history:
        return _refuse(facts, "no_version_history")
    active = versions.get_version(text_id, number, day)
    if active:
        row, status = active, "in_force"
    elif day < history[0]["valid_from"]:
        row, status = history[0], "not_yet_existing"
    else:
        prior = [v for v in history if v["valid_from"] <= day]
        row = prior[-1]
        if not row["repeal_date"] or row["repeal_date"] > day:
            return _refuse(facts, "no_supported_interval")
        status = "repealed"

    with closing(versions._get_connection()) as db:
        owner = _text(db, text_id)
        if not owner:
            return _refuse(facts, "missing_text_evidence")
        repeal = status == "repealed"
        instrument = row["repealing_text_id"] if repeal else row["modifying_text_id"]
        review = None if repeal else _reviewed_wording(row, instrument)
        if review and review["status"] == "review_outdated":
            return _refuse(facts, "changed_since_documentary_review")
        citations = review["citations"] if review else _citation(db, row, instrument, repeal=repeal)
        applicable_texts = [owner]
        if instrument and instrument != text_id:
            amending_text = _text(db, instrument)
            if not amending_text:
                return _refuse(facts, "missing_text_evidence")
            applicable_texts.append(amending_text)
    if not citations:
        return _refuse(facts, "missing_source")
    # For a negative decision these dates identify the boundary, never an active version.
    circular = versions._normalize_type(owner["type"]) == "circulaire"
    temporal = status
    if active:
        current = versions.get_version(text_id, number)
        if current and current["version_id"] == row["version_id"]:
            temporal = "current"
        elif row["valid_from"] > date.today().isoformat():
            temporal = "future"
        else:
            temporal = "historical"
    facts.update(article_id=row["article_id"], temporal_status=temporal,
                 repealed_as_of=repeal, applicable_texts=applicable_texts,
                 hierarchy_rank=owner["rank_level"], interpretation_only=circular,
                 documentary_status=review["status"] if review else None,
                 verification_status=row["verification_status"], status=status, valid_from=row["valid_from"], valid_to=row["valid_to"],
                 repeal_date=row["repeal_date"], citations=citations, evidence_version_id=row["version_id"])
    article = f"{text_id}, article {number}"
    if status == "not_yet_existing":
        facts["decision"] = f"Au {day}, {article} n’existe pas encore dans la chronologie du corpus. Première version le {row['valid_from']}."
    elif status == "repealed":
        facts["decision"] = f"Au {day}, {article} est abrogé depuis le {row['repeal_date']}."
    else:
        if not (row["content"] or "").strip():
            return _refuse(facts, "missing_wording")
        facts.update(version=row["version_id"], version_number=row["version_number"],
                     wording=row["content"] if not review or review["quote"] else None)
        facts["wording_review_required"] = bool(review and not review["quote"])
        if circular:
            facts.update(status="interpretation_only", decision=f"{article} au {day} — {INTERPRETATION}.")
        else:
            facts["decision"] = f"Au {day}, la version {row['version_number']} de {article} est en vigueur depuis le {row['valid_from']}."
        if temporal == "historical":
            facts["decision"] += " Il s’agit d’une version historique."
        if facts["wording_review_required"]:
            facts["decision"] += " La transcription doit être corrigée avant citation littérale."
    return facts


def circular_facts(text_id):
    """Identify a cited circular even when the corpus contains no article timeline for it."""
    facts = dict(kind="instrument", text_id=text_id, citations=[])
    with closing(versions._get_connection()) as db:
        text = _text(db, text_id)
    if not text or versions._normalize_type(text["type"]) != "circulaire":
        return _refuse(facts, "no_identified_circular")
    facts.update(status="interpretation_only", interpretation_only=True, applicable_texts=[text],
                 hierarchy_rank=text["rank_level"], decision=f"{text_id} — {INTERPRETATION}.",
                 citations=[dict(text_id=text_id, source_url=text["source_url"])])
    return facts


def conflict_facts(text_a, text_b):
    """Compare the rank of two identified instruments in a caller-specified conflict.

    Ranking does not establish that a conflict exists or date either text's entry into force.
    """
    facts = dict(kind="conflict", texts=[], winner=None, review_required=False, citations=[])
    if text_a == text_b:
        return _refuse(facts, "two_distinct_texts_required")
    with closing(versions._get_connection()) as db:
        texts = [_text(db, text_id) for text_id in (text_a, text_b)]
    if not all(texts):
        return _refuse(facts, "text_outside_corpus")
    comparison = versions.rank_conflict(*texts)
    for text, side in zip(texts, ("a", "b")):
        text["rank"] = comparison["rank_" + side]
        text["role"] = INTERPRETATION if comparison["type_" + side] == "circulaire" else "texte normatif"
    facts.update(texts=texts, citations=[dict(text_id=t["text_id"], source_url=t["source_url"])
                                         for t in texts])
    if comparison["rule"] == "unknown_legal_rank":
        return _refuse(facts, "unknown_rank")
    if comparison["rule"] == "same_rank":
        labels = [f"{t['text_id']} (signé le {t['date_signed'] or 'jour inconnu'})" for t in texts]
        facts.update(status="same_rank_review", review_required=True,
                     decision=f"Même rang : {' et '.join(labels)}. Aucun choix automatique. À soumettre à l’enseignant.")
    else:
        winner = comparison["prevailing_text"]
        facts.update(status="higher_rank", winner=winner,
                     decision=comparison["explanation"])
    for t in texts:
        if t["role"] == INTERPRETATION:
            facts["decision"] += f" {t['text_id']} : {INTERPRETATION}."
    return facts

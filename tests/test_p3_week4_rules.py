import json
import sqlite3
from contextlib import closing
from shutil import copyfile

import pytest

from eval.rag_pipeline import rag_answer
from src.rag import rule_answer
from src.versions import versions
from src.versions.rules import REFUSAL, INTERPRETATION, article_facts, conflict_facts

LAW = "loi-90-11"


@pytest.mark.parametrize("day,status,version_id", [
    ("1991-12-26", "not_yet_existing", None),
    ("1991-12-27", "in_force", 18),
    ("1996-07-11", "in_force", 18),
    ("1996-07-12", "in_force", 12),
])
def test_article_73_4_boundaries(day, status, version_id):
    facts = article_facts(LAW, "73-4", day)
    assert (facts["status"], facts["version"]) == (status, version_id)
    assert bool(facts.get("wording")) == (version_id is not None)
    source = facts["citations"][0]
    assert source["text_id"] == ("ordonnance-96-21" if version_id == 12 else "loi-91-29")
    assert source["printed_page"] == ("7" if version_id == 12 else "2167-2168")


@pytest.mark.parametrize("number", ["22", "23", "24", "25", "26"])
def test_delayed_repeal_uses_the_repealing_source(number):
    assert article_facts(LAW, number, "1997-03-11")["status"] == "in_force"
    for day in ("1997-03-12", None):
        facts = article_facts(LAW, number, day)
        assert facts["status"] == "repealed"
        assert facts["repeal_date"] == "1997-03-12"
        assert facts["version"] is None and "wording" not in facts
        assert facts["citations"][0]["text_id"] == "ordonnance-97-03"
        assert facts["citations"][0]["printed_page"] == "7"
        assert {c["provision"] for c in facts["citations"]} == {"Art. 8", "Art. 9"}


def test_hierarchy_in_either_order_and_same_rank():
    for pair in [("loi-14-10", "decret-legislatif-94-03"), ("decret-legislatif-94-03", "loi-14-10")]:
        facts = conflict_facts(*pair)
        assert facts["status"] == "same_rank_review" and facts["winner"] is None
        assert facts["review_required"] and all(t["rank"] == t["rank_level"] == 2 for t in facts["texts"])
        assert all(t["date_signed"] in facts["decision"] for t in facts["texts"])
        assert "rang" in facts["decision"] and len(facts["citations"]) == 2
    facts = conflict_facts("loi-91-29", "ordonnance-96-21")
    assert facts["review_required"] and facts["winner"] is None
    assert {t["date_signed"] for t in facts["texts"]} == {"1991-12-21", "1996-07-09"}
    assert all(t["date_signed"] in facts["decision"] for t in facts["texts"])


def test_outside_corpus_refuses_without_calling_model(monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Unexpected model call")
    monkeypatch.setattr(rule_answer, "generate_cached", unexpected)
    for question in ("Version de l’article 999 ?", "Version de l’article 22 de la loi 99-99 ?"):
        response = rag_answer(question)
        assert response["answer"] == REFUSAL and response["facts"]["citations"] == []
    assert conflict_facts("loi-14-10", "loi-99-99")["status"] == "refused"


def test_real_request_to_rag_and_untrusted_model_result(monkeypatch):
    def unsupported(prompt, **kwargs):
        assert json.loads(prompt)["FACTS"]["status"] == "in_force"
        return '{"decision":"abrogé", "notes":[999], "extrait":-1, "source_url":"unrelated"}'
    monkeypatch.setattr(rule_answer, "generate_cached", unsupported)
    response = rag_answer("Quelle était la version de l’article 73-4 au 1996-07-12 ?")
    assert response["facts"]["version"] == 12
    assert "en vigueur" in response["answer"]
    assert "unrelated" not in response["answer"] and "abrogé" not in response["answer"]
    assert response["facts"]["citations"][0]["source_url"] in response["answer"]
    with pytest.raises(ValueError):
        rag_answer("Version de l'article 22 au 1997-03-11 ?", date="1997-03-12")


def test_circular_is_only_interpretation_in_an_isolated_fixture(tmp_path, monkeypatch):
    # The distributed DB has no circular. This fixture changes only a disposable copy.
    path = tmp_path / "fixture.db"
    copyfile(versions.DEFAULT_DB_PATH, path)
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE texts SET type='circulaire', rank_level=5 WHERE text_id=?", (LAW,))
        db.commit()
    monkeypatch.setattr(versions, "DEFAULT_DB_PATH", path)
    facts = article_facts(LAW, "73", "1992-01-01")
    assert facts["status"] == "interpretation_only" and INTERPRETATION in facts["decision"]
    ranks = conflict_facts(LAW, "loi-91-29")
    assert ranks["winner"] == "loi-91-29" and INTERPRETATION in ranks["decision"]


def test_timeline_gap_is_not_a_repeal(tmp_path, monkeypatch):
    path = tmp_path / "gap.db"
    copyfile(versions.DEFAULT_DB_PATH, path)
    with closing(sqlite3.connect(path)) as db:
        db.execute("UPDATE versions SET valid_to='1996-07-09' WHERE version_id=18")
        db.commit()
    monkeypatch.setattr(versions, "DEFAULT_DB_PATH", path)
    facts = article_facts(LAW, "73-4", "1996-07-11")
    assert (facts["status"], facts["reason"]) == ("refused", "no_supported_interval")


def test_historical_and_current_are_explicit_with_source_and_rank():
    historical = article_facts(LAW, "73-4", "1996-07-11")
    current = article_facts(LAW, "73-4")
    assert (historical["temporal_status"], current["temporal_status"]) == ("historical", "current")
    assert historical["article_id"] == "loi-90-11-art-73-4"
    assert historical["hierarchy_rank"] == 2 and not historical["interpretation_only"]
    assert [t["text_id"] for t in historical["applicable_texts"]] == [LAW, "loi-91-29"]
    assert article_facts(LAW, "73-4", "1991-12-26")["temporal_status"] == "not_yet_existing"
    assert article_facts(LAW, "22")["repealed_as_of"]


def test_week4_unsupported_question_fails_closed_before_retrieval(monkeypatch):
    from eval import rag_pipeline
    def unexpected(*args, **kwargs):
        pytest.fail("A topical overlap cannot establish an answer.")
    monkeypatch.setattr(rag_pipeline, "search", unexpected)
    monkeypatch.setattr(rule_answer, "generate_cached", unexpected)
    result = rag_pipeline.week4_answer("Quel crédit immobilier reçoit un travailleur ?")
    assert result["answer"] == REFUSAL and result["facts"]["reason"] == "no_identified_corpus_evidence"


def test_model_is_pinned_even_when_external_config_disagrees(monkeypatch):
    seen = []
    def render(prompt, **kwargs):
        seen.append(kwargs["model_name"])
        return '{"notes":[1],"extrait":null}'
    monkeypatch.setattr(rule_answer, "generate_cached", render)
    result = rag_answer("Version de l’article 31 ?", config={"llm": {"model": "other"}})
    assert seen == ["openai/gpt-oss-120b"]
    assert result["facts"]["citations"][0]["printed_page"] == "7"


def test_documentary_review_matches_all_19_chains_and_official_pages():
    import csv
    from pathlib import Path
    root = Path(__file__).resolve().parents[1]
    with (root / "data/week3/full_wording_review.csv").open(encoding="utf-8-sig") as f:
        human_rows = list(csv.DictReader(f))
    with (root / "data/week4/wording_review.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    key = lambda row: row["version_ids"]
    assert len(rows) == len({key(row) for row in rows}) == 19
    assert {key(row) for row in rows} == {key(row) for row in human_rows}
    for row in rows:
        for index, interval in enumerate(row["intervals"].split("|")):
            facts = article_facts(LAW, row["article"], interval.split("/")[0])
            assert facts["documentary_status"] == row["documentary_status"]
            assert facts["version"] == int(row["version_ids"].split(",")[index])
            assert all(source["printed_page"] for source in facts["citations"])
    baseline = article_facts(LAW, "97", "1995-06-01")
    assert baseline["citations"][0]["printed_page"] == "496"
    assert baseline["citations"][0]["source_url"].endswith("#page=10")
    amended = article_facts(LAW, "146 bis", "2018-01-01")
    assert [c["printed_page"] for c in amended["citations"]] == ["45", "8-9"]


def test_corrected_inherited_wording_is_available():
    response = rag_answer("Version de l’article 152 ?", dry_run=True)
    assert response["facts"]["version"] == 52
    assert not response["facts"]["wording_review_required"]
    assert "accords collectifs," in response["facts"]["wording"]
    assert "de l’un de ses descendants" in article_facts(LAW, "54")["wording"]


def test_changed_database_wording_invalidates_prior_documentary_check(tmp_path, monkeypatch):
    copyfile(versions.DEFAULT_DB_PATH, tmp_path / "changed.db")
    monkeypatch.setattr(versions, "DEFAULT_DB_PATH", tmp_path / "changed.db")
    with closing(sqlite3.connect(versions.DEFAULT_DB_PATH)) as db:
        db.execute("UPDATE versions SET content='test fixture' WHERE version_id=18")
        db.commit()
    result = article_facts(LAW, "73-4", "1995-01-01")
    assert result["status"] == "refused" and result["reason"] == "changed_since_documentary_review"


def test_identified_circular_without_a_version_is_an_interpretation(tmp_path, monkeypatch):
    from eval.rag_pipeline import week4_answer
    path = tmp_path / "circular.db"
    copyfile(versions.DEFAULT_DB_PATH, path)
    with closing(sqlite3.connect(path)) as db:
        # Rename only a disposable, unversioned test instrument; no real circular exists in the DB.
        db.execute("UPDATE texts SET text_id='circulaire-fixture', type='circulaire', rank_level=5 "
                   "WHERE text_id='ordonnance-97-02'")
        db.commit()
    monkeypatch.setattr(versions, "DEFAULT_DB_PATH", path)
    result = week4_answer("Statut de la circulaire-fixture ?", dry_run=True)
    assert result["facts"]["interpretation_only"] and INTERPRETATION in result["answer"]
    assert "version" not in result["facts"]
    assert week4_answer("circulaire-absente", dry_run=True)["answer"] == REFUSAL


def test_verified_source_locators_distinguish_printed_page_and_pdf_index():
    for number, day, printed, pdf in [
        ("12", "1991-01-01", "489", 3), ("22", "1992-01-01", "490", 4),
        ("72", "1991-01-01", "494", 8), ("73", "1991-01-01", "494", 8),
        ("87", "1992-01-01", "495", 9), ("73", "1992-01-01", "2167", 4),
    ]:
        citation = article_facts(LAW, number, day)["citations"][0]
        assert citation["printed_page"] == printed
        assert citation["source_url"].endswith(f"#page={pdf}")

def test_legislative_decree_corpus_rank_and_ingestion_agree(tmp_path):
    from src.collect.split_issue import classify
    from src.common.init_db import init_db
    from src.versions.hierarchy import LEGAL_HIERARCHY

    kind, rank, _ = classify("Décret législatif n° 94-03")
    assert (kind, rank) == ("decret_legislatif", LEGAL_HIERARCHY["loi"])
    fixture = tmp_path / "pre_correction.db"
    copyfile(versions.DEFAULT_DB_PATH, fixture)
    with closing(sqlite3.connect(fixture)) as con:
        con.execute("UPDATE texts SET rank_level=3 WHERE type=?", (kind,))
        con.commit()
    init_db(fixture)
    with closing(sqlite3.connect(fixture)) as con:
        assert con.execute("SELECT rank_level FROM texts WHERE type=?", (kind,)).fetchall() == [(2,), (2,)]
    comparison = versions.rank_conflict("decret-legislatif-94-09", LAW)
    assert comparison["winner"] == "equal"
    assert all(day in comparison["explanation"] for day in ("1994-05-26", "1990-04-21"))
    assert versions.rank_conflict(kind, "decret_executif")["winner"] == "text_a"


def test_snmg_vocabulary_and_lexical_mentions_remain_distinct():
    from src.graph.build_graph import extract_concepts, build_graph

    assert all(extract_concepts(form) == ["snmg"] for form in ("SNMG", "salaire national minimum garanti"))
    assert extract_concepts("SMIC ou prime") == []
    graph = build_graph(versions.DEFAULT_DB_PATH)
    concept = graph.nodes["concept:snmg"]
    assert concept["status"] == "vocabulary_validated"
    assert concept["source_url"].endswith("F2015008.pdf#page=11")
    mentions = [edge for _, _, edge in graph.in_edges("concept:snmg", data=True)]
    assert len(mentions) == 5
    assert all(e["relation"] == "mentions" and e["status"] == "lexical_match_unreviewed" for e in mentions)

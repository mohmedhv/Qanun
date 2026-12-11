"""P5 week 4: multi-step chain. Fake LLM and fake search: no network, no API call."""
import pytest

from eval.rag_pipeline import build_prompt
from src.rag import chain
from src.rag.chain import parse_rules, run_chain
from src.versions.versions import get_version

CONFIG = {"llm": {"model": "test-model", "api_key": "x"}, "paths": {"cache": "/nonexistent-cache-dir"}}
STEPS = ["1 rules", "2 graph", "3 retrieval", "4 model", "5 citation check"]


def _art(number, **version):
    v = get_version("loi-90-11", number, version.pop("date", None))
    return {"number": number, "text_id": "loi-90-11", "text": v["content"], "valid_from": v["valid_from"],
            "valid_to": v["valid_to"], "version_status": v["status"], "version_id": v["version_id"],
            "repealing_text_id": v["repealing_text_id"], "modifying_text_id": v["modifying_text_id"]}


class FakeLLM:
    def __init__(self, answer="(a) RÉPONSE COURTE\nJe ne trouve pas de règle dans le corpus."):
        self.calls, self.prompts, self.answer = 0, [], answer

    def __call__(self, prompt, system_instruction=None, config=None):
        self.calls += 1
        self.prompts.append(prompt)
        return self.answer


def fake_search(numbers):
    return lambda question, date, k: [_art(n, date=date) for n in numbers]


# Rules -------------------------------------------------------------------------
def test_rules_dated_year_means_end_of_year():
    r = parse_rules("Quelle était la durée légale du travail par semaine en 1995 ?")
    assert (r["route"], r["question_date"], r["article"]) == ("dated", "1995-12-31", None)


def test_rules_amended_since_and_article():
    r = parse_rules("L'article 73‑4 a-t-il été modifié depuis 1995 ?")
    assert (r["route"], r["since"], r["article"], r["question_date"]) == ("amended_since", "1995-01-01", "73-4", None)


def test_rules_hierarchy_names_the_lower_text_type():
    r = parse_rules("Un décret exécutif peut-il fixer le SNMG autrement que l'article 87 de la loi 90-11 ?")
    assert r["route"] == "hierarchy" and r["article"] == "87"
    assert "decret-executif" in r["lower_types"] and "decret-legislatif" not in r["lower_types"]


@pytest.mark.parametrize("question", ["Quel est le préavis de démission en France ?",
                                      "Que dit le droit français sur la période d'essai ?"])
def test_rules_foreign_law_is_refused(question):
    assert parse_rules(question)["route"] == "refuse"


def test_rules_plain_question():
    assert parse_rules("Un contrat de travail peut-il être oral ?")["route"] == "plain"


# Chain -------------------------------------------------------------------------
def test_refusal_makes_no_model_call_and_stops_at_rules():
    llm = FakeLLM()
    res = run_chain("Quel est le préavis de démission en France ?", run=True, llm=llm,
                    search_fn=lambda *a: pytest.fail("search must not run"), config=CONFIG)
    assert llm.calls == 0 and res["api_calls"] == 0 and res["refused"] is True
    assert [s["step"] for s in res["trace"]] == ["1 rules"]
    assert "Je ne trouve pas de règle dans le corpus." in res["answer"]


def test_trace_has_the_five_steps_in_order(tmp_path):
    llm = FakeLLM("(a) RÉPONSE COURTE\n44 heures.\n(c) ARTICLES CITÉS\n- Article 22, version 1990-04-27 au 1997-03-11")
    res = run_chain("Quelle était la durée légale du travail par semaine en 1995 ?", run=True, llm=llm,
                    search_fn=fake_search(["22", "24"]), config=CONFIG)
    assert [s["step"] for s in res["trace"]] == STEPS
    assert llm.calls == 1 and res["citations_valid"] is True and res["versions_valid"] is True


def test_dry_run_makes_no_call():
    llm = FakeLLM()
    res = run_chain("Quelle était la durée légale du travail par semaine en 1995 ?", run=False, llm=llm,
                    search_fn=fake_search(["22"]), config=CONFIG)
    assert llm.calls == 0 and res["answer"] is None and res["new_call_needed"] is True
    assert [s["step"] for s in res["trace"]] == STEPS[:4]


def test_q04_fix_prompt_carries_version_status_and_dates():
    llm = FakeLLM()
    run_chain("Quelle était la durée légale du travail par semaine en 1995 ?", run=True, llm=llm,
              search_fn=fake_search(["22"]), config=CONFIG)
    prompt = llm.prompts[0]
    assert "valable du 1990-04-27 au 1997-03-11" in prompt
    assert "applicable le 1995-12-31 : oui" in prompt
    assert "abrogé par ordonnance-97-03" in prompt
    assert "DATE DE LA QUESTION : 1995-12-31" in prompt


def test_plain_prompt_is_unchanged_from_week_3():
    arts = [{"number": "8", "text_id": "loi-90-11", "text": "T8", "valid_from": "1990-04-27"}]
    expected = "CONTEXTE (Articles de loi) :\n--- Article 8 (loi-90-11) ---\nT8\n\n\n\nQUESTION :\nQ ?"
    assert build_prompt("Q ?", arts) == expected
    assert build_prompt("Q ?", arts, with_versions=False, question_date="1995-01-01", facts="x") == expected


def test_amended_since_keeps_only_later_texts():
    llm = FakeLLM()
    res = run_chain("L'article 73-4 a-t-il été modifié depuis 1995 ?", run=True, llm=llm,
                    search_fn=fake_search(["73-4"]), config=CONFIG)
    events = res["trace"][1]["output"]["events"]
    assert [(e["label"], e["provision"]) for e in events] == [("Ordonnance n° 96-21", "Art. 9")]
    assert res["trace"][1]["output"]["graph_citations_valid"] is True
    assert "loi n° 91-29" not in llm.prompts[0].lower().split("faits vérifiés")[1]


def test_hierarchy_uses_rank_conflict_and_loi_prevails():
    llm = FakeLLM()
    res = run_chain("Un décret exécutif peut-il fixer le SNMG autrement que l'article 87 de la loi 90-11 ?",
                    run=True, llm=llm, search_fn=fake_search(["87"]), config=CONFIG)
    conflicts = res["trace"][1]["output"]["rank_conflicts"]
    assert conflicts and all(c["prevailing_text"] == "loi-90-11" and c["rule"] == "lex_superior" for c in conflicts)
    assert all(c["type_a"] == "decret_executif" for c in conflicts)
    assert "verifie_index_jo" in llm.prompts[0]


def test_named_article_missed_by_search_is_added_from_p3():
    res = run_chain("Quelle était la règle de l'article 22 en 1995 ?", run=False,
                    search_fn=fake_search(["24"]), config=CONFIG)
    retrieval = res["trace"][2]["output"]
    assert [a["number"] for a in retrieval["articles"]] == ["24", "22"]
    assert retrieval["forced"].startswith("article 22, version 1")


def test_citation_check_flags_article_not_retrieved():
    llm = FakeLLM("(c) ARTICLES CITÉS\n- Article 22\n- Article 999")
    res = run_chain("Quelle était la durée légale du travail par semaine en 1995 ?", run=True, llm=llm,
                    search_fn=fake_search(["22"]), config=CONFIG)
    assert res["citations_valid"] is False
    assert res["trace"][4]["output"]["citations"]["hallucinated"] == ["999"]


def test_demo_questions_cover_the_four_routes():
    assert [parse_rules(q)["route"] for _, q in chain.DEMO] == ["dated", "amended_since", "hierarchy", "refuse"]


# Step 5 post-processing (code, not model): rank_conflict sentence + confidence cap ----------
C3_QUESTION = "Un décret exécutif peut-il fixer le SNMG autrement que l'article 87 de la loi 90-11 ?"
C3_MODEL_ANSWER = ("(a) RÉPONSE COURTE\nNon.\n\n(c) ARTICLES CITÉS\n- Loi n° 90-11, Article 87\n\n"
                   "(d) CONFIANCE ET LIMITES\n- **Niveau de confiance** : élevé.\n- Limites : décret absent.")


def test_c3_step5_adds_rank_conflict_sentence_before_section_d():
    res = run_chain(C3_QUESTION, run=True, llm=FakeLLM(C3_MODEL_ANSWER), search_fn=fake_search(["87"]), config=CONFIG)
    post = res["trace"][4]["output"]["post_processing"]
    assert "la loi n° 90-11 (rang 2) prévaut sur un décret exécutif (rang 3)" in post["rank_sentence_added"]
    assert res["answer"].index("rank_conflict") < res["answer"].index("(d) CONFIANCE")
    assert res["model_answer"] == C3_MODEL_ANSWER  # the model's own answer is kept
    assert "rank_sentence_added" in res["trace"][4]["decision"]


def test_c3_step5_caps_confidence_when_graph_links_are_unverified():
    res = run_chain(C3_QUESTION, run=True, llm=FakeLLM(C3_MODEL_ANSWER), search_fn=fake_search(["87"]), config=CONFIG)
    capped = res["trace"][4]["output"]["post_processing"]["confidence_capped"]
    assert capped["from"] == "élevé" and capped["to"] == "faible"
    assert any("verifie_index_jo" in link for link in capped["unverified_links"])
    assert "**Niveau de confiance** : faible. (plafonné à « faible »" in res["answer"]
    assert "élevé" not in res["answer"].split("(d) CONFIANCE")[1]
    assert "confidence_capped" in res["trace"][4]["decision"]


def test_confidence_is_capped_even_if_the_model_gives_none():
    res = run_chain(C3_QUESTION, run=True, llm=FakeLLM("(a) RÉPONSE COURTE\nNon (Article 87)."),
                    search_fn=fake_search(["87"]), config=CONFIG)
    assert res["answer"].rstrip().endswith("non vérifiés au JO officiel).")
    assert "Niveau de confiance : faible" in res["answer"]


def test_verified_graph_links_leave_confidence_unchanged():
    answer = ("(a) RÉPONSE COURTE\nOui, par l'ordonnance n° 96-21 (art. 9).\n(c) ARTICLES CITÉS\n- Article 73-4\n"
              "(d) CONFIANCE ET LIMITES\nNiveau de confiance : élevé.")
    res = run_chain("L'article 73-4 a-t-il été modifié depuis 1995 ?", run=True, llm=FakeLLM(answer),
                    search_fn=fake_search(["73-4"]), config=CONFIG)
    assert res["answer"] == answer
    assert res["trace"][4]["output"]["post_processing"] == {"rank_sentence_added": None, "confidence_capped": None}


def test_c2_provision_from_graph_facts_is_not_flagged():
    answer = "(a) Oui, modifié par l'ordonnance n° 96-21 (art. 9).\n(c) ARTICLES CITÉS\n- Article 73-4"
    res = run_chain("L'article 73-4 a-t-il été modifié depuis 1995 ?", run=True, llm=FakeLLM(answer),
                    search_fn=fake_search(["73-4"]), config=CONFIG)
    cit = res["trace"][4]["output"]["citations"]
    assert cit["graph_provision"] == ["9"] and cit["hallucinated"] == [] and res["citations_valid"] is True


@pytest.mark.parametrize("status,limited", [
    ("verifie_jo_officiel", False), ("verifie_index_jo", True),
    ("verifie_copie_publiee", True), ("portal_listed_unverified", True),
])
def test_confidence_policy_on_each_used_edge(status, limited):
    facts = {"events": [{"label": "Official event", "edge_status": "verifie_jo_officiel"}],
             "lower_texts": [{"label": "Text", "edge_status": status}]}
    assert bool(chain.unverified_edges(facts)) is limited

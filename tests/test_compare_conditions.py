"""Frozen comparison. Fake LLM and retrieval methods; no network."""
import csv

from eval import compare_conditions as cc

CONFIG = {"llm": {"model": "test-model", "api_key": "x"}, "paths": {"cache": "/nonexistent-cache-dir"}}
QUESTIONS = [{"question_id": f"Q{i}", "question": f"Question {i} ?", "category": "", "date": None,
              "reference": str(i)} for i in range(1, 5)]


def fake_search(question, date, k=5):
    return [{"number": "8", "text_id": "loi-90-11", "text": "T"}]


def fake_graph_search(question, date, k=5):
    return [{"number": "73", "text_id": "loi-90-11", "text": "Graph result"}]


class FakeLLM:
    def __init__(self):
        self.calls = 0

    def __call__(self, prompt, system_instruction=None, config=None):
        self.calls += 1
        return f"answer {self.calls}"


def test_dry_run_plans_3_jobs_per_question_and_makes_no_call():
    jobs = cc.plan_jobs(QUESTIONS, CONFIG, search_fn=fake_search, graph_search_fn=fake_graph_search)
    s = cc.summary(jobs)
    assert len(jobs) == 12 and s["new_calls"] == {"A": 4, "B": 4, "C": 4} and s["total"] == 12
    assert {cc.CONDITIONS[job["condition"]] for job in jobs} == {"llm_alone", "hybrid", "hybrid_graph"}
    assert "Graph result" in next(job for job in jobs if job["condition"] == "C")["prompt"]


def test_dry_run_counts_repeated_hybrid_prompts_once():
    same_search = lambda question, date, k=5: fake_search(question, date, k)
    jobs = cc.plan_jobs(QUESTIONS[:1], CONFIG, search_fn=same_search, graph_search_fn=same_search)
    assert cc.summary(jobs)["new_calls"] == {"A": 1, "B": 1, "C": 0}
    assert next(job for job in jobs if job["condition"] == "C")["new_call"] is False


def test_run_requires_frozen_hash(tmp_path):
    qfile = tmp_path / "q.csv"
    qfile.write_text("question_id,question\nQ1,Q ?\n", encoding="utf-8")
    freeze = tmp_path / "frozen.sha256"
    assert cc.is_frozen(qfile, freeze) is False
    freeze.write_text(f"{cc.sha256(qfile)}  q.csv\n")
    assert cc.is_frozen(qfile, freeze) is True
    qfile.write_text("question_id,question\nQ1,Q changed ?\n", encoding="utf-8")
    assert cc.is_frozen(qfile, freeze) is False


def test_blinded_sheet_has_empty_scores_and_key_maps_back():
    llm = FakeLLM()
    jobs = cc.plan_jobs(QUESTIONS, CONFIG, search_fn=fake_search, graph_search_fn=fake_graph_search)
    rows = cc.run_jobs(jobs, llm, CONFIG)
    assert llm.calls == 12
    sheet, key = cc.blind(rows)
    assert all(row[c] == "" for row in sheet for c in cc.SCORE_COLUMNS)
    assert "condition" not in cc.SHEET_COLUMNS and "condition_name" not in cc.SHEET_COLUMNS
    answer_of = {(r["question_id"], r["condition"]): r["answer"] for r in rows}
    shown = {(s["question_id"], s["label"]): s["answer"] for s in sheet}
    for k in key:
        assert shown[(k["question_id"], k["label"])] == answer_of[(k["question_id"], k["condition"])]
    assert {tuple(sorted(k["condition"] for k in key if k["question_id"] == q["question_id"])) for q in QUESTIONS} == {("A", "B", "C")}


def test_blank_scoring_sheet_matches_the_script_columns():
    with (cc.ROOT / "eval" / "scoring_sheet_blank.csv").open(encoding="utf-8-sig") as f:
        rows = list(csv.reader(f))
    assert rows == [cc.SHEET_COLUMNS]


def test_load_questions_reads_p4_and_p5_formats(tmp_path):
    p4 = tmp_path / "p4.csv"
    p4.write_text("question_id,question,expected_article_number\nQ001,Quoi ?,2\n", encoding="utf-8")
    p5 = tmp_path / "p5.csv"
    p5.write_text("question_id,question,category,reference_articles\nQ10,En France ?,hors_perimetre,\n", encoding="utf-8")
    assert cc.load_questions(p4)[0]["reference"] == "2"
    assert cc.load_questions(p5)[0]["category"] == "hors_perimetre"

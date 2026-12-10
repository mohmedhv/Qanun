import csv
import json

from src.search import evaluate


def test_evaluate_handles_none_without_false_failure(tmp_path, monkeypatch):
    questions = tmp_path / "questions.csv"

    with questions.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(
            f,
            fieldnames=[
                "question_id",
                "question",
                "split",
                "expected_cite_id",
            ],
        )
        writer.writeheader()
        writer.writerow({
            "question_id": "T001",
            "question": "Article 73",
            "split": "dev",
            "expected_cite_id": "article-73",
        })
        writer.writerow({
            "question_id": "T002",
            "question": "Question without supported citation",
            "split": "dev",
            "expected_cite_id": "NONE",
        })

    docs = [{"cite_id": "article-73", "text": "Example"}]

    class FakeIndex:
        def __init__(self, documents):
            self.documents = documents

        def search(self, question, k=5):
            return [(self.documents[0], 1.0)]

    monkeypatch.setattr(evaluate, "QUESTIONS", questions)
    monkeypatch.setattr(evaluate, "OUT", tmp_path / "results.csv")
    monkeypatch.setattr(evaluate, "SUMMARY", tmp_path / "metrics.json")
    monkeypatch.setattr(evaluate, "FAILURES", tmp_path / "failures.csv")

    monkeypatch.setattr(evaluate, "load_documents", lambda: docs)
    monkeypatch.setattr(evaluate, "BM25Index", FakeIndex)
    monkeypatch.setattr(evaluate, "E5Index", FakeIndex)
    monkeypatch.setattr(
        evaluate,
        "reciprocal_rank_fusion",
        lambda a, b, k: a,
    )

    evaluate.main()

    summary = json.loads(
        (tmp_path / "metrics.json").read_text(encoding="utf-8")
    )

    assert summary["none_questions_by_split"]["dev"] == 1
    assert summary["metrics"]["dev"]["bm25"]["n"] == 1
    assert (
        summary["none_evaluation_status"]
        == "PENDING_EXPLICIT_ABSTENTION_DECISION"
    )

    with (tmp_path / "failures.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        failures = list(csv.DictReader(f))

    assert all(r["question_id"] != "T002" for r in failures)

    with (tmp_path / "results.csv").open(
        encoding="utf-8-sig", newline=""
    ) as f:
        results = list(csv.DictReader(f))

    assert len(results) == 2
    assert any(r["expected_cite_id"] == "NONE" for r in results)

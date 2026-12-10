import csv

from eval.p4.evaluate_week4 import (
    evaluate_independent_questions,
    load_questions,
    write_independent_outputs,
)


def test_independent_questions_without_split_and_none_abstention(tmp_path):
    questions_path = tmp_path / "questions.csv"
    with questions_path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(
            handle,
            fieldnames=[
                "question_id",
                "question",
                "answer_type",
                "date",
                "expected_cite_id",
            ],
        )
        writer.writeheader()
        writer.writerow({
            "question_id": "T01",
            "question": "Which articles apply?",
            "answer_type": "combined",
            "date": "",
            "expected_cite_id": "article-a;article-b",
        })
        writer.writerow({
            "question_id": "T02",
            "question": "Is a citation supported?",
            "answer_type": "no_answer",
            "date": "",
            "expected_cite_id": "NONE",
        })

    questions = load_questions(questions_path, require_split=False)

    def fake_search(question, date=None, k=5):
        if question.startswith("Which"):
            return [
                {"cite_id": "article-x", "score": 0.9},
                {"cite_id": "article-a", "score": 0.8},
                {"cite_id": "article-b", "score": 0.7},
            ]
        return [{"cite_id": "article-x", "score": 0.2}]

    def fake_graph_search(question, date=None, k=5):
        if question.startswith("Which"):
            return [
                {"cite_id": "article-a", "score": 0.8},
                {"cite_id": "article-b", "score": 0.7},
            ]
        return [
            {"cite_id": "graph-only", "graph_expanded": True, "score": 1.0},
            {"cite_id": "article-x", "score": 0.2},
        ]

    rows, summary = evaluate_independent_questions(
        questions,
        abstention_threshold=0.5,
        search_fn=fake_search,
        graph_search_fn=fake_graph_search,
    )

    citation_rows = [row for row in rows if row["question_id"] == "T01"]
    assert [row["hit@3"] for row in citation_rows] == [1, 1]
    assert citation_rows[0]["top3"] == "article-x;article-a;article-b"

    none_rows = [row for row in rows if row["question_id"] == "T02"]
    assert len(none_rows) == 2
    assert all(row["abstention_fired"] == 1 for row in none_rows)
    assert all(row["abstention_correct"] == 1 for row in none_rows)
    assert summary["none_questions"] == 1

    per_question, _ = write_independent_outputs(
        rows,
        summary,
        tmp_path / "independent",
    )
    with per_question.open(encoding="utf-8-sig", newline="") as handle:
        written = list(csv.DictReader(handle))
    assert len(written) == 4
    assert written[-1]["abstention_fired"] == "1"

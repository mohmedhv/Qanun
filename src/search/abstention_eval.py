"""Evaluation helpers for normal citations and NONE questions."""


def is_none_question(expected_cite_id):
    return str(expected_cite_id).strip().upper() == "NONE"


def evaluate_citation(expected_cite_id, ranked_ids):
    """Evaluate a normal question with one expected citation."""
    if is_none_question(expected_cite_id):
        raise ValueError("Use evaluate_abstention for NONE questions")

    rank = next(
        (i for i, cite_id in enumerate(ranked_ids, 1)
         if cite_id == expected_cite_id),
        None
    )

    return {
        "rank": rank,
        "hit@1": int(rank is not None and rank <= 1),
        "hit@3": int(rank is not None and rank <= 3),
        "hit@5": int(rank is not None and rank <= 5),
        "mrr@5": 1 / rank if rank is not None and rank <= 5 else 0,
    }


def evaluate_abstention(expected_cite_id, predicted_cite_id, abstained):
    """Evaluate an explicit abstention decision."""
    if not is_none_question(expected_cite_id):
        raise ValueError("This is not a NONE question")

    correct = bool(abstained) and predicted_cite_id is None

    return {
        "question_type": "NONE",
        "abstention_correct": int(correct),
        "false_citation": int(predicted_cite_id is not None),
    }

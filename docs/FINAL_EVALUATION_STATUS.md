# Evaluation status for submission — 12 December 2026

The AI-assisted review from `eval/final-human-review` (fa0b204), now included on `main`, contains a five-document filter review and the blinded 30-answer draft. This is not independent human-only scoring. The draft includes five interactively accepted judgments and 25 AI-proposed judgments; final human review remains necessary. A clean, blank scoring handoff is at `eval/scoring_sheet_independent_handoff.csv`.

| Pooled draft measure (all three conditions) | Count |
|---|---:|
| Correct | 10/30 |
| Partial | 10/30 |
| Incorrect | 10/30 |
| Correct out-of-scope refusals | 6/9 |
| Incorrect in-scope refusals | 4/21 |
| Source flags pending | 19/30 |

No comparison by condition is reported. The project lead's current local checkout contains `eval/compare_key.csv` and `eval/compare_answers.csv` as ignored files; they are not tracked or included in the repository. Keep them closed until the independent scorer finishes, and do not rerun generation or guess labels. IQ10 needs legal adjudication because historical Article 72 was repealed; the AI-assisted filter review has one borderline disagreement (decree 26-268), with 4/5 agreement. No hallucination rate or independent-human accuracy is claimed.

The historical comparison (November 26–27, 10 questions) remains separate: LLM alone 0 correct, 4 partial, 6 incorrect; RAG 4 correct, 2 partial, 4 incorrect. See original evaluation artifacts and `docs/llm_vs_rag.md`.

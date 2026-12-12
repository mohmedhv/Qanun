# Evaluation status for submission — 12 December 2026

The AI-assisted review branch `eval/final-human-review` (fa0b204) contains a five-document filter review and the blinded 30-answer draft. This is not independent human-only scoring. The draft includes five interactively accepted judgments and 25 AI-proposed judgments; final human review remains necessary.

| Pooled draft measure (all three conditions) | Count |
|---|---:|
| Correct | 10/30 |
| Partial | 10/30 |
| Incorrect | 10/30 |
| Correct out-of-scope refusals | 6/9 |
| Incorrect in-scope refusals | 4/21 |
| Source flags pending | 19/30 |

No comparison by condition is reported: the original `eval/compare_key.csv` and `eval/compare_answers.csv` are ignored by Git and were not available on the evaluation worktree. Recover the original files from the project lead, without rerunning generation or guessing labels. Preserve the accepted scoring commit before unblinding. IQ10 needs adjudication because historical Article 72 was repealed; the filter review has one borderline disagreement (decree 26-268), with 4/5 agreement, not an estimate of population accuracy. No hallucination rate or independent-human accuracy is claimed.

The historical comparison (November 26–27, 10 questions) remains separate: LLM alone 0 correct, 4 partial, 6 incorrect; RAG 4 correct, 2 partial, 4 incorrect. See original evaluation artifacts and `docs/llm_vs_rag.md`.

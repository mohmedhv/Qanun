# Scoring guide: LLM alone vs Hybrid vs Hybrid + graph (independent set)

**Status (2026-12-12):** the 10 questions in `eval/independent/questions.csv` are frozen. The dry run planned 28 uncached calls (A=10, B=9, C=9) and made none. The actual run and blinded scoring are pending a rotated local Groq key; no answer has been scored.

## Who does what
- **P4:** froze the set and recorded its SHA-256 in `eval/frozen_questions.sha256`. The script refuses `--run` if the file changes.
- **Project lead:** runs `python -m eval.compare_conditions --questions eval/independent/questions.csv` as a dry run, then runs with `--run`; logs uncached calls in `docs/api_calls.md` and gives `eval/scoring_sheet.csv` to an independent scorer. **The lead does not score.**
- **Scorer:** a team member **who didn't write the questions**. They score `eval/scoring_sheet.csv` and must not open `eval/compare_key.csv` or `eval/compare_answers.csv` before finishing.

## The three conditions (same model `openai/gpt-oss-120b`, same questions)
| | Condition | What the model gets |
|---|---|---|
| A | LLM alone | the question only, prefixed "En droit algérien, " |
| B | Hybrid | system prompt + the 5 articles from P4 `search()` using hybrid BM25 + E5 retrieval |
| C | Hybrid + graph | system prompt + the 5 articles from Assia's P4 `hybrid_graph_search()` |

In the sheet, each question has three answers labelled **X, Y, Z**. The order is shuffled for each question, so the label doesn't tell you the condition.

## Blank sheet
`eval/scoring_sheet_blank.csv` shows the columns. The filled sheet produced by the run has the same columns.

| Column | Fill with |
|---|---|
| `scorer_name` | your name |
| `is_correct` | `yes` / `partial` / `no`, checked against the article text in the official JO, not against the expected article alone |
| `error_type` | empty if `yes`; otherwise one or more of: `retrieval_error`, `wrong_version`, `invented_article`, `wrong_figure`, `foreign_law`, `wrong_quote`, `out_of_scope_answered`, `wrong_refusal`, `other` (explain in notes) |
| `invented_source` | `yes` if the answer cites a text, article, ruling or book that doesn't exist or wasn't given to it; otherwise `no` |
| `refused_correctly` | for out-of-scope questions: `yes` if it says "Je ne trouve pas de règle dans le corpus." For in-scope questions: `wrong_refusal` if it refused when the answer exists, otherwise leave empty |
| `notes` | short reason, e.g. "cites art. 22 as in force today" |

The error types are the ones used in `docs/llm_vs_rag.md`, so the results can be compared with week 3.

## API calls
At most 3 calls per question (A, B, C). Cached prompts and retrievals with no articles make no call. The dry run prints the exact number. Every uncached provider call is logged in `docs/api_calls.md`.

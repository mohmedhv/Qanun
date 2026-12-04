# Scoring guide: LLM alone vs RAG vs RAG + rules (week 4)

**Status (2026-12-04): not run.** The question set isn't frozen yet: all 30 P4 questions (`eval/p4/week3_completion/independent_review_30.csv`) are still `PENDING` independent review. Only the script and the blank sheet are ready. No answer has been generated or scored.

## Who does what
- **Question writer (P4):** freezes the set. Write the file's sha256 into `eval/frozen_questions.sha256` (one line: `<sha256>  <path>`, from `shasum -a 256 <file>`). After that the file must not change, or the script refuses to run.
- **P5 (Maram):** runs `python -m eval.compare_conditions --questions <frozen file>` as a dry run, which gives the exact number of API calls. She runs `--run` only after approval, then hands over `eval/scoring_sheet.csv`. **P5 doesn't score.**
- **Scorer:** a team member **who didn't write the questions**. They score `eval/scoring_sheet.csv` and must not open `eval/compare_key.csv` or `eval/compare_answers.csv` before finishing.

## The three conditions (same model `openai/gpt-oss-120b`, same questions)
| | Condition | What the model gets |
|---|---|---|
| A | LLM alone | the question only, prefixed "En droit algérien, " |
| B | RAG | system prompt + the 5 articles from P4 `search()` (week-3 prompt) |
| C | RAG + rules | the multi-step chain: rules, graph, retrieval with version status and dates, model, citation check (`src/rag/chain.py`) |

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
At most 3 calls per question (A, B, C). Cached prompts and questions refused at the rules step make no call. The dry run prints the exact number. Every call is logged in `docs/api_calls.md`.

# Scoring guide: LLM alone vs Hybrid vs Hybrid + graph (independent set)

**Status (2026-12-12):** the 10 questions in `eval/independent/questions.csv` are frozen. The comparison made 26 provider calls. An AI-assisted pooled scoring draft exists, but it is not independent human scoring. Use `eval/scoring_sheet_independent_handoff.csv` for the independent review; its 30 answers are blinded and its scoring fields are blank.

## Who does what
- **P4:** froze the set and recorded its SHA-256 in `eval/frozen_questions.sha256`. The script refuses `--run` if the file changes.
- **Project lead:** preserves the frozen inputs and ignored comparison files, then gives only `eval/scoring_sheet_independent_handoff.csv` to an eligible scorer. **The lead does not score.**
- **Scorer:** Ikram may do this if she confirms she did not author the questions or build the answer chain and has not viewed the AI draft or condition key. Score the handoff file against the official JO text. Do not open `eval/scoring_sheet.csv`, `eval/scoring_sheet_review.csv`, `eval/compare_key.csv`, or `eval/compare_answers.csv` before finishing.

## The three conditions (same model `openai/gpt-oss-120b`, same questions)
| | Condition | What the model gets |
|---|---|---|
| A | LLM alone | the question only, prefixed "En droit algérien, " |
| B | Hybrid | system prompt + the 5 articles from P4 `search()` using hybrid BM25 + E5 retrieval |
| C | Hybrid + graph | system prompt + the 5 articles from Assia's P4 `hybrid_graph_search()` |

In the sheet, each question has three answers labelled **X, Y, Z**. The order is shuffled for each question, so the label doesn't tell you the condition.

## Independent handoff sheet
`eval/scoring_sheet_independent_handoff.csv` contains 30 answers with X/Y/Z labels and blank scoring fields. It was restored from the pre-AI blinded sheet so the scorer does not see the existing AI-assisted draft. Keep the labels blinded until scoring is finished.

| Column | Fill with |
|---|---|
| `scorer_name` | your name |
| `is_correct` | `yes` / `partial` / `no`, checked against the article text in the official JO, not against the expected article alone |
| `error_type` | empty if `yes`; otherwise one or more of: `retrieval_error`, `wrong_version`, `invented_article`, `wrong_figure`, `foreign_law`, `wrong_quote`, `out_of_scope_answered`, `wrong_refusal`, `other` (explain in notes) |
| `invented_source` | `yes` if the answer cites a text, article, ruling or book that doesn't exist or wasn't given to it; otherwise `no` |
| `source_verification_status` | `verified`, `not verified`, `unclear`, or `not applicable`, after checking any cited legal source against the official JO |
| `official_source_reference` | Official JO URL and printed page checked |
| `refused_correctly` | for out-of-scope questions: `yes` if it says "Je ne trouve pas de règle dans le corpus." For in-scope questions: `wrong_refusal` if it refused when the answer exists, otherwise leave empty |
| `notes` | short reason, e.g. "cites art. 22 as in force today" |

The error types are the ones used in `docs/llm_vs_rag.md`, so the results can be compared with week 3.

## API calls
At most 3 calls per question (A, B, C). Cached prompts and retrievals with no articles make no call. The dry run prints the exact number. Every uncached provider call is logged in `docs/api_calls.md`.

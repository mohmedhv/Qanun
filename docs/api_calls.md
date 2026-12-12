# External API call log

The LLM wrapper (`src/rag/llm_cache.py`, Groq) records every uncached provider call as one JSON line in the ignored cache directory's `api_calls.jsonl`. Never put keys or private data in the log. Counts below come from that file (line count before and after each run). All calls use `openai/gpt-oss-120b`; the fallback `openai/gpt-oss-20b` was never used.

| date | member | model | purpose | number of calls |
|---|---|---|---|---|
| 2026-11-13 | Maram | openai/gpt-oss-120b | First LLM-alone baseline, 10 questions, no jurisdiction in the prompt | not recorded: this cache and log are absent from the workspace. The results were replaced by the 2026-11-26 rerun. |
| 2026-11-21 | Maram | openai/gpt-oss-120b | RAG pipeline test, 1 question ("Un contrat de travail peut-il être oral ?") | 1 |
| 2026-11-26 | Maram | openai/gpt-oss-120b | LLM-alone baseline rerun, 10 questions, prompt "En droit algérien, …" (Q10, out of scope, sent as written) | 10 |
| 2026-11-26 | Maram | openai/gpt-oss-120b | LLM-assisted extraction on 25 hard amendment records (9 prompts) | 9 |
| 2026-11-26 | Maram | openai/gpt-oss-120b | Replay of the extraction from the cache | 0 |
| 2026-11-27 | Maram | openai/gpt-oss-120b | Extraction rerun on P3's new amendments data (10 prompts, 8 from the cache) | 2 |
| 2026-11-27 | Maram | openai/gpt-oss-120b | RAG run on the 10 questions (P4 hybrid search, top 5, system prompt) | 10 |
| 2026-12-04 | Maram | — | Week 4: stale tests, docs, chain and comparison script built and tested with a fake LLM and `--dry-run` | 0 |
| 2026-12-04 | Maram | openai/gpt-oss-120b | Multi-step chain demo (`python -m src.rag.chain --demo --run`): C1 dated, C2 amended since, C3 hierarchy; C4 (refusal) stops at the rules step with no call. Log 32 → 35 lines | 3 |
| 2026-12-12 | Project lead | — | Dry run of 10 frozen independent questions for LLM alone, Hybrid, and Hybrid + graph; 28 uncached calls estimated, no provider call made | 0 |
| 2026-12-12 | Project lead | openai/gpt-oss-120b | LLM alone vs Hybrid vs Hybrid + graph on 10 frozen independent questions; two repeated prompts were served from cache during the batch | 26 |
| **Total logged** | | | | **61** |

**How to count:** `wc -l cache/llm/api_calls.jsonl` before and after each run. The difference is that run's number of calls. The historical 35 calls are from the earlier entries above; this run added 26, bringing the project total to 61. Its first dry run estimated 28 because the planner counted two repeated prompts twice. `eval.compare_conditions` now deduplicates prompts when estimating future calls. Cached answers and dry runs add no line.

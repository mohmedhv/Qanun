# Jurideazor — Final demonstration interface

English, chat-first, emerald and gold, light/dark. Includes optional local conversation history (off by default; no conversation reasoning across turns). French legal questions are the supported scope. Local-only, not intended for public hosting.

## Run from project root (Windows)

```powershell
python -m pip install -r requirements-ui.txt
python -m pytest -q
python -m jurideazor_ui.server
```

Open http://127.0.0.1:8765. Stop with Ctrl+C. Existing corpus and retrieval dependencies are required. Hybrid is the default; local E5 weights are required for genuine hybrid inference. A BM25 diagnostic fallback can be selected with `$env:JURIDEAZOR_SEARCH_METHOD="bm25"` (do not compare its performance to hybrid); remove that override for the final demo. The benchmark button explicitly uses hybrid.

## What to show

- Legal Assistant: actual P4 evidence review, source links, exact article and historical version lookup, abstention; no provider calls. History is optional local browser storage, not backend memory. Saved results reflect the original query.
- Advanced Search, Library, Timeline, Legal Relations: real corpus data and retrieval/relations.
- System Demonstration: four saved P5 chains (dated, amendment, hierarchy, refusal), marked historical; current P5 chain in cache-only/dry-run mode; side-by-side historical LLM-alone/RAG comparisons and independent scoring progress. The P5 chain is separate from P4 evidence approval; its checks are limited and do not guarantee answer-level correctness. Version links inspect current recorded versions by ID and number; graph events are recorded context. The blind scoring answers/key are not exposed.
- Evaluation Lab: saved P4 post-ingestion 10-question metrics, or rerun the existing P4 evaluator with no LLM calls; does not replace full RAG evaluation.
- System Insights: actual SQLite counts.

## Optional live P5 generation

The current repository specifies Groq `openai/gpt-oss-120b` as teacher-approved; confirm with the team before demo. Keep the existing model and do not put a real key into Git. Configure an ignored `.env` or `config.yaml` using the repository instructions. For a deliberate live demonstration only:

```powershell
$env:JURIDEAZOR_ALLOW_LIVE_MODEL="1"
python -m jurideazor_ui.server
```

On System Demonstration, select Allow Groq call and confirm for each public legal question. The server rejects a different configured model and rejects live permission unless the environment switch is enabled. Cache-only mode uses the default `cache/llm` directory and never includes an API key in its chain config. Without a cached answer, it displays the real dry-run trace, not a fabricated answer. Never send personal/confidential information. To disable provider calls, stop the server and remove the environment switch (`Remove-Item Env:JURIDEAZOR_ALLOW_LIVE_MODEL -ErrorAction SilentlyContinue`). No live provider call was tested in the review environment.

## Validation and limitations

See `docs/FINAL_INTEGRATION_AUDIT.md`. All original tests and 16 UI/integration tests passed on the archived commit with a BM25 diagnostic environment. E5 inference and live provider calls were not executed. Retest the integrated UI with the team's actual environment and approved public questions. The independent comparison has a 30-answer AI-assisted draft on eval/final-human-review. If present, the demonstration shows pooled draft counts only. The original key and unblinded answers are ignored by Git and were not supplied. Do not infer condition scores or report a hallucination rate. The professor's latest message prioritizes demonstrating work already completed; no autonomous agent, new legal functions, or mandatory real tool addition is required.

AI assistance is disclosed in `docs/AI_USAGE.md`. No modifications to legal content, database, retrieval ranking, threshold or frozen questions were made by this integration update.

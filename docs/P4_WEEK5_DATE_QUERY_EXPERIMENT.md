# Week 5 — Stage 5: controlled date-query experiment

This is an **offline development experiment**, not an adopted search policy. It compares original questions with a variant that removes a single supported trailing French or ISO point date introduced by `le` or `au`. The original question is always used for scope, legal identity and temporal routing. Both retrieval arms use exactly the same resolved date, k=5, hybrid method and existing Week 4 grounding gate. No LLM calls, answer approval, threshold change, or corpus modification.

Run from the repository root:

```powershell
python -m pytest tests/test_date_query_experiment_week5.py -q --tb=short
python -m eval.p4.compare_date_query_week5 --date 2026-12-11 --output eval/p4/week5_date_query_development.json
```

The ten existing `dev` questions in `eval/p4/questions.csv` receive the same artificial date. The existing reference IDs are retained as **diagnostic labels only**: they have not been revalidated for that date. The dated corpus excludes untracked base articles; some expected references may be missing or not applicable. Reference matches are not legal accuracy. Test and independent rows are not evaluated by this script. No frozen inputs are edited. The program records input hashes, checks them again at completion, and refuses to overwrite an existing output report. Ignored embedding caches may be created. No API key is required for an LLM; the existing E5 setup must be available.

The report includes both query forms, dates, ranks, source-backed candidates, traces, handoff decisions and changes. Inspect per-question changes, especially incorrect new handoffs; do not select the new query because it improves a previously observed independent question. A future adoption requires a separately justified relevance policy and appropriate development/held-out validation. No automatic use of this transformation is enabled. The narrow pattern is not a complete temporal-language parser; it intentionally skips many formats and ambiguous constructions. Even a valid date may be substantive to the question, so this experiment does not establish equivalence in general.

Local tests use fixtures and injected retrieval, not the full Qanun database. Full repository tests and real paired results must be run in the integrated environment. Existing P1/P3 data gaps remain; version-only articles can already be indexed through `search_service._versioned_documents`, so absence from the base articles table alone does not prove non-retrievability.

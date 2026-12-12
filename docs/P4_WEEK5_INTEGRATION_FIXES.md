# Week 5 integration fixes — Windows report paths and exact article lookup

## Observed failures (integrated Windows run, 2026-12-11)

The contributor reported 352 full-suite tests passing and an unchanged frozen benchmark, but the coverage audit failed with `ValueError: Unexpected protected input set`. Stage 5 used `str(Path.relative_to(...))`, which produces backslashes on Windows; Stage 6 expected POSIX keys. The original report must be retained, not regenerated or modified to pass the audit.

The explicit query `Article 73 de la loi 90-11` also returned `review_required / explicit_target_not_source_backed`: Article 73-4 ranked first, Article 73 was absent from the five results, and P3 nevertheless returned its applicable version and citations. This is a P4 exact-reference retrieval limitation, not a missing P3 version.

## Corrections

- Normalize only separators in saved protected-input keys, then enforce the same exact whitelist, reject duplicate aliases and malformed SHA-256 digests, and compare every file's raw hash before and after the audit. New Stage 5 runs use `Path.as_posix()` for stable keys. Existing reports remain unchanged. The output contains the normalized protected-input mapping and the raw original report hash.
- `grounded_review` opts into exact identity retrieval when the existing conservative router resolves a single article of Law 90-11 (including its existing default-law convention). Query P3's applicable version and require consistency with P3 facts; send the full version through the unchanged Evidence Verifier and prompt-boundary re-verification. The trace records `method=exact_article_lookup`, `score=null` (no fabricated RRF score). Missing or unverified versions do not fall back to other articles. Negative temporal facts retain their existing route. Foreign/ambiguous instruments, comparisons and specialized graph requests retain the existing guards. No default P5 production chain change; no change to general hybrid retrieval, thresholds, Stage 3 regression semantics or frozen labels.
- Exact identity and source matching are not proof of answer relevance, legal completeness or final correctness; no LLM calls, human-review claim or answer approval.

## Validation

The new tests exercise Windows-style report keys, tampering and path aliases; exact article identity and historical version selection against temporary SQLite fixtures; missing/unverified targets; wrong instrument; negative temporal facts; and preservation of the original regression path. The fixture isolates the external documentary-review CSV (no team corpus available locally), not the actual P3 version queries or P4 verifier. 141 Week 5 tests passed in the available source-only environment, including 13 additional tests. Full-project tests and the original report audit must be verified on the contributor's machine. Expected full suite: 365 if the prior 352 tests and all new tests are discovered. The real Windows report was not available as JSON locally; the diagnosis is based on the serialization code and supplied traceback.

Run from repository root, after applying the patch:

```powershell
python -m pytest tests/test_date_query_coverage_week5.py tests/test_exact_article_review_week5.py -q --tb=short
python -m pytest tests/ -q --tb=short
python -m eval.independent.validate_questions --check-frozen
python -m eval.p4.audit_date_query_coverage_week5 --report eval/p4/week5_date_query_development.json --output eval/p4/week5_date_query_coverage.json
python -m src.rag.grounded_review "Article 73 de la loi 90-11" --date 2026-12-11
```

Do not overwrite the historical report if protected inputs changed. Audit it against its original snapshot or run a separately named new experiment. For the unchanged corpus, the coverage result should be 0/10, covered metrics null, unexpected handoffs 5 and 6. The exact lookup should return version ID 2 for Article 73, a nonempty prompt preview, zero API calls and `answer_approved=false`, subject to successful verification on the actual corpus.

## Remaining work

General retrieval relevance and answer-level correctness are not established. Upstream corpus and temporal coverage issues remain pending. Do not adopt the experimental query variant. The optional exact lookup is a distinct structured lookup, not a ranking improvement on the frozen set. P4 should report these limits and coordinate with P5 for actual answer validation. ChatGPT assisted with this patch and tests; the contributor must verify the integrated run.

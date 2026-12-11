# Qanun — P4 Week 5 delivery checkpoint

**Contributor:** Assia Dib (P4)  
**Date:** 2026-12-11  
**Branch:** `p4-week5`  
**Status:** P4 implementation checkpoint validated on the contributor's Windows environment; cross-team integration and answer-level validation remain open.

## Delivered components

- Source evidence verification against P3 applicable versions and registered sources, using read-only SQLite access.
- Conservative grounding and abstention, with source identity, version, temporal status, citations, retrieval signals and graph-context roles recorded in traces.
- Frozen regression evaluator; no modification of the frozen benchmark or calibration threshold.
- Optional P5 review preview with French/ISO point-date resolution, conflicting-date rejection and evidence re-verification at the prompt boundary.
- Exact article lookup for supported explicit Law 90-11 references, separate from hybrid ranking. No fabricated ranking score or substitution of a similar article.
- Experimental date-query normalization and coverage-aware evaluation; Windows/POSIX protected-path compatibility, preserving SHA-256 checks.

## Validation observed on Windows

| Checkpoint | Full-suite passing tests |
|---|---:|
| Integrated baseline (`fbb8ce3`) | 224 |
| Evidence verification | 247 |
| Grounding | 280 |
| Frozen regression evaluator | 290 |
| P5 review preview | 320 |
| Date-query experiment | 339 |
| Coverage audit | 352 |
| Integration fix | 365 |

Final observed run: 365 passed in 22.17 s; focused integration tests: 26 passed in 4.08 s. Frozen benchmark validation: `unchanged since the freeze`. These are contributor-reported test outputs, not independent legal sign-off.

## Evaluation findings

### Frozen regression baseline (recorded in commit `b837021`)

Ten questions: seven labeled answerable and three NONE. Both the V1 and Week 5 gates produced three matching reference handoffs, one unexpected reference handoff, and three withheld answerable cases; neither handed off a candidate for the three NONE questions. Expected reference Hit@5: 5/7. Expected source-backed coverage in the retrieved five: 3/7. These are reference-level results, not final-answer correctness. The frozen set has already been observed and is a regression set, not a fresh held-out test. No demonstrated ranking improvement.

### Date-query development experiment

Ten development questions were evaluated with the same imposed date, 2026-12-11. The temporal index contained 23 unique citation IDs; none of the ten expected references was present. Raw Hit@5 was 0 for both variants. Coverage-conditioned Hit@5 and MRR are undefined (`null`), not zero. Unexpected handoffs: five for original queries and six for date-cleaned queries. The latter must not be adopted on this evidence. The report records `automatic_adoption=false` and `PROTECTED INPUTS UNCHANGED: True`. Keep the original experiment report and its separate coverage audit. Do not overwrite them after upstream changes.

### Optional review-path demonstrations

- French point date `15 mars 1995` resolved to `1995-03-15`; Article 22 ranked first and was source-backed, but the unchanged threshold withheld the handoff.
- Conflicting caller and question dates produced `review_required` without retrieval or prompt construction.
- Explicit Article 22 query as of 2026-12-11 returned repeal facts according to P3, not current wording or an inferred replacement rule.
- Explicit `Article 73 de la loi 90-11` as of 2026-12-11 returned `ready_for_p5_review`, `exact_article_lookup`, `loi-90-11-art-73`, version ID 2, source-backed evidence and a nonempty prompt preview.
- All demonstrated previews had zero LLM API calls and `answer_approved=false`. General relevance, sufficiency and actual LLM output correctness have not been established. The default P5 production chain has not been switched to this path.

## Open dependencies and next acceptance checks

- P1/P2/P3: coordinate ingestion, structure and temporal registration of Ordinance 97-03 Article 2, absent from the inspected article and version tables. P2 owns article structuring/chunking under the shared contract; P3 owns version management. Confirm the scope of baseline version coverage for Articles 15 and 68 and other original articles before declaring an upstream defect.
- IQ08 and IQ09: Articles 68 and 15 are present as original texts, but no version history was available. Do not silently promote provisional evidence.
- IQ10: retain the frozen reference labels. Article 72's repeal can be relevant negative historical evidence, not an applicable current rule. Article 73 and potentially Article 73-4 serve distinct normative roles. Article 73-4 was retrieved from versions despite absence from the original article table. The original-text snapshot and version status have different semantics; reconcile their use via the data contract, not destructive rewriting.
- P4: general-question relevance remains unresolved; a source-backed candidate is not necessarily relevant (IQ02). After upstream delivery, preserve the old baseline, validate the shared data contract, run full tests and frozen validation, and produce separately named reports against the new snapshot.
- P5: coordinate actual model-answer evaluation, citation identity, quotation fidelity, sufficiency, and safe refusal. Do not claim an approved legal answer from a prompt preview alone.

## Reproduction

Run from repository root:

```powershell
python -m pytest tests/ -q --tb=short
python -m eval.independent.validate_questions --check-frozen
python -m src.rag.grounded_review "Article 73 de la loi 90-11" --date 2026-12-11
```

Archived reports: `eval/p4/week5_grounding_regression.json`, `eval/p4/week5_date_query_development.json`, `eval/p4/week5_date_query_coverage.json`. The coverage audit checks the original report and protected-input hashes; use a new report name for a new snapshot.

## AI assistance disclosure

ChatGPT assisted with P4 code, tests, documentation, integration analysis and experimental evaluation design. Assia Dib executed and reported the Windows integration tests and diagnostic results. The initial date-query experiment did not account for temporal corpus coverage, and the first coverage-audit implementation had a Windows path-normalization defect; both limitations are recorded. No independent human legal verification or actual LLM answer evaluation is claimed for this checkpoint.

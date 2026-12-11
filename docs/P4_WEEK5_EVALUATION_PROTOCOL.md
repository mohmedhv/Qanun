# P4 Week 5 — frozen regression protocol (stage 3)

## Observed Windows results, 11 December 2026

Integration baseline fbb8ce3: 224 passing tests. Stage 1: 247 passing. Stage 2: 280 passing in 12.91 s, 33 new tests, frozen benchmark unchanged. Diagnostic cases (not independent questions):

| Case | Status | Reason |
|---|---|---|
| EV01 | review_required | top_candidate_not_source_backed_no_promotion |
| EV02 | review_required | below_existing_development_threshold |
| EV03 | temporal_fact_only | explicit_target_not_in_force |
| EV04 | out_of_scope | explicit_foreign_law_signal |

EV03 recorded P3 repeal date 1997-03-12, Ordinance 97-03 Arts. 8 and 9, and replacement_rule_established=false. EV01 and EV02 retained relevant candidate IDs but withheld automatic handoff. These are reported diagnostic outputs, not independent legal sign-off. DB unchanged and zero LLM calls in the run.

## Pre-specified evaluation

Run `python -m eval.independent.validate_questions --check-frozen`, then `python -m eval.p4.evaluate_grounding_week5`. Commit this protocol before running the regression. The script validates the canonical frozen CSV SHA-256 against the historical freeze, expects 10 questions and 3 NONE labels, forces hybrid RRF, and evaluates the existing V1 gate and the stage-2 routed grounding gate on the same five legal results when dates agree. No threshold search. For an early routing decision the V1 baseline is still retrieved for comparison, but stage 2 bypasses retrieval. The report records any date-parsing difference. Undated baseline queries retain None (current/provisional corpus semantics), so the run date is recorded; earlier Week 4 measurements are not directly comparable as controlled experiments across different database snapshots. The historical 20-question metrics are not overwritten.

The JSON report contains per-question ranks, verification trace, routing, negative temporal facts, expected cite-ID intersections, all/partial expected handoffs, unexpected handoffs, NONE false handoffs, and answerable cases withheld. A NONE with no handoff is not a proven correct refusal; a matching citation is not a verified legal answer. A combined question requires all expected IDs for full reference coverage. Negative temporal facts are reported separately, not counted as an active citation handoff. No human legal review or LLM answer accuracy is inferred. Prior frozen-set results have already been observed; this is a regression, not a fresh held-out experiment.

The script checks raw SHA-256 of the DB, frozen files, graph and chunks before and after. It does not overwrite reports (use `--output` with a new filename for another run). E5 may create ignored embedding caches or require the local model; LLM calls are zero. The existing P5 default chain is unchanged. Full actual data are not in the source-only archive; run on the project machine to measure real outcomes. Local synthetic checks validate the evaluator, not the actual benchmark.

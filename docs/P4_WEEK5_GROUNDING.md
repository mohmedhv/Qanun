# P4 Week 5 — conservative grounding handoff (stage 2)

Baseline: local integration `fbb8ce3`; stage 1 reported 247 tests passing on Windows and frozen questions unchanged. Stage 1 real-corpus smoke run (2026-12-11): 9/20 retrieved items source-backed, 10 provisional, 1 insufficient; no LLM calls and unchanged DB SHA-256. These are 20 candidate occurrences across four diagnostic questions, not a legal-accuracy metric or independent evaluation. EV01 returned arts 73 and 73-4 at ranks 2/3, EV02 returned historical art 22 first, EV03 returned other source-backed articles but not the repealed requested art 22, EV04 retrieved no source-backed article for explicit French-law question.

## Design

- `src/search/grounding_policy.py`: pure selection policy, independent of P5 and SQLite. Reuses existing Week 4 V1 development RRF threshold `0.03278688524590164` on the original top hybrid article only. Does not silently promote a lower-ranked verified article. Non-RRF scores cannot be compared with the calibrated RRF threshold. Checks source-backed status, identity, version and date. An explicit target can narrow candidates by full text/article identity, not by bare number alone.
- `src/rag/grounded_retrieval.py`: opt-in application adapter reuses P5 `parse_rules`, P3 `article_facts`, and P4 `evidence_search`. Stops known foreign-law queries before retrieval. Explicit unambiguous references default to Law 90-11 if no instrument named (disclosed in trace). Other named instruments, multi-article and ambiguous references are deferred rather than incorrectly mapped. For explicit negative temporal facts, preserve P3 citations and dates, but pass no active article to generation and do not claim the replacement rule is established. Specialized hierarchy/graph questions are delegated, not executed by this adapter. The year-end convention for year-only questions comes from P5.
- `eval/p4/diagnose_grounding_week5.py`: runs the same four smoke cases without changing scored outputs, frozen questions or database; no LLM calls. E5 may use a cached model or attempt download if unavailable.

Statuses: `ready_for_p5_review` (only a candidate handoff; not answer approval), `review_required` (no automatic handoff), `abstain` (no eligible article), `out_of_scope` (explicit detected foreign-law signal), `temporal_fact_only` (documented negative temporal evidence, not replacement rule), `delegate_to_p5_rules` (specialized route). No source can establish relevance just by being verified; all decisions retain `answer_approved=False`, `relevance_verified=False`, `legal_evidence_verified=False`. The conservative policy may have low coverage, especially with only 30 tracked articles and a very restrictive prior threshold. No threshold tuning on smoke cases or independent questions. No claims of independent human review.

Scope parser is intentionally limited: P5's existing French patterns and French code identifiers do not cover every foreign jurisdiction or mixed legal request. Arabic-script and explicitly comparative queries go to review, not foreign-law refusal; no claim of Arabic query support. Missing detected foreign signal does not prove Algerian jurisdiction. Exact reference identity is not entailment. The policy is not a substitute for the P5 post-generation citation and version verifier. P5 default chain (including its forced P3 candidates) is unchanged; before production integration, all model-bound candidates must be checked and specialized routes agreed with P5. The adapter makes no model call and never emits a legal answer.

## Test and run

```powershell
python -m pytest tests/test_grounding_policy_week5.py -q --tb=short
python -m pytest tests/ -q --tb=short
python -m eval.independent.validate_questions --check-frozen
python -m eval.p4.diagnose_grounding_week5
```

To explicitly reproduce hybrid retrieval for the diagnostic if needed, set `JURIDEAZOR_SEARCH_METHOD=hybrid` in the shell and restore the previous value afterwards. No re-evaluation of the independent benchmark has yet been performed; these are engineering checks only. Local source-only validation: 33 new cases plus 23 stage-1 cases and 6 existing abstention cases = 62 passes. Full real-corpus checks remain to be run by P4. No existing files are replaced by this stage.

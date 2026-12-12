# P4 Week 5 — Stage 6: coverage-aware audit and delivery status

## Observed integrated run (2026-12-11, before upstream corrections)

User's PowerShell outputs: 339 full-suite tests passed, frozen benchmark unchanged; Stage 4 commit `7ef59c9`, original grounding regression report commit `b837021`.

Stage 5 compared two query forms on ten existing development questions artificially dated 2026-12-11. The temporal index contained 23 distinct citation IDs. None of the ten expected references was present. Raw reference Hit@5 was 0/10 for both arms. The original arm handed off five unexpected references; the date-removed arm handed off six. Rank orders changed on all ten questions. This is a corpus-coverage limitation and a handoff safety concern, not evidence of a ranking improvement. Conditional Hit@5 and MRR have no denominator and must be null, not zero. The reference labels were not independently validated for the imposed date. No adoption of the experimental variant is justified.

## Reproducible audit

```powershell
python -m pytest tests/test_date_query_coverage_week5.py -q --tb=short
python -m eval.p4.audit_date_query_coverage_week5 --report eval/p4/week5_date_query_development.json --output eval/p4/week5_date_query_coverage.json
```

The audit reconstructs the exact dated index using the existing document loader (no BM25/E5 query or model generation), verifies the protected input hashes recorded in the original report before and after reconstruction, and refuses to overwrite an output. It separates absent, partial, full and no-reference coverage. Unexpected handoffs remain visible even when labels are absent from the index. Raw reference hits and coverage-conditioned metrics are both retained. No production code or threshold is modified. This requires the same corpus and raw input hashes as the recorded experiment; after upstream corrections run a new experiment with new output names, not a retroactive rewrite of this report. The hash check does not independently authenticate the report or prove the source texts are legally complete.

## Cross-team dependency clarification

The accepted `docs/data_contract.md` explicitly assigns base article structuring and chunk building to P2, and the version loading to P3. P1 provides source material; P2 must be included in any ingestion-to-index correction. This clarifies ownership, not individual fault. The contract permits version-only articles created by amendments (see graph known limitations), and P4 already indexes those from `versions`; absence from the original base article table is not itself a retrieval bug. Article 73-4 appeared in the Stage 5 top five for multiple rows. Preserve the original article text and authoritative temporal facts. The discrepancy in Article 72's base and version statuses requires clarification of the data contract rather than manual rewriting of the historical wording. Missing version coverage requires documented source verification, not a blanket assumption that untracked articles are in force. P4 owns ranking and handoff safety; `source_backed` is not a proof of relevance. IQ10's repealed Article 72 may serve as negative historical evidence; the frozen references must not be edited, and active rules must not be confused with repeal evidence.

## Week 5 status and remaining limitations

- Stages 1–3: evidence identity, provenance, temporal verification, conservative handoff and frozen regression trace. Observed frozen regression: 5/7 reference-bearing questions with a reference hit at five; 3/7 with an expected source-backed result; both V1 and Week 5 passed three expected handoffs and one unexpected handoff, with three reference-bearing questions not handed off. Three NONE questions had no handoff. These are retrieval/handoff metrics, not legal answer correctness. No retrieval gain demonstrated. The undated regression used the run date rather than a fixed historical cutoff; comparisons across runs require matching temporal assumptions.
- Stage 4: opt-in review preview, French point-date resolution, conflicting-date guard, evidence re-verification and trace. Existing default P5 chain is unchanged. No LLM answer evaluation yet; no final answer is approved by this module. The positive path should be exercised on the integrated corpus (e.g., explicit Article 73, Law 90-11, on 2026-12-11). An explicit reference tests identity/preview, not general-question relevance.
- Stages 5–6: experimental date normalization and coverage-aware audit. No tuning, no adoption, no new independent evaluation. The real corpus must be reevaluated after P1/P2/P3 changes. New development questions and held-out evaluation are needed before adopting a different query or relevance policy.
- AI assistance: ChatGPT assisted in writing the Week 5 code, fixture tests and documentation; the P4 contributor ran integrated Windows tests and diagnostics. No live Groq model calls were made in these stages. Record assistance in the shared AI usage log according to the team's format.

Local audit tests use synthetic reports and temporary input snapshots; they do not access the full integrated Qanun database. The full repository test suite and actual coverage audit must run on the contributor's machine.

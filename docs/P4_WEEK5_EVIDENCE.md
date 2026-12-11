# P4 — Week 5, retrieval evidence verification (stage 1)

Baseline: `fbb8ce3` (local integration of latest main); 224 prior tests reported by P4 on Windows. This stage adds files only. No corpus, frozen benchmark, ranking, calibration, P3 timeline, P5 prompt or API behaviour is changed.

## Architecture and responsibilities

- `src/search/evidence_verifier.py`: verifies a candidate against the P3 SQLite-backed version API and `article_facts`, plus a read-only SQLite lookup of untracked P2 articles/chunks. Checks full citation identity, version ID, applicable date, exact stored wording or stored paragraph, version metadata and recorded provenance. P3 remains the authority for dates, repeal, hierarchy and wording-review policy.
- `src/search/evidence_search.py`: opt-in retrieval entry point using existing citation-first graph search. Calls the verifier for each ranked candidate; retains retrieval scores, rank, graph evidence and verification reason. Graph-only material is context, never a substitute for article wording. Does not call an LLM. Does not modify input candidates or rerank them.
- `eval/citation_verifier.py` remains P5's post-generation citation check. The new tool is a pre-generation diagnostic; it is not wired into the default P5 chain. A later handoff must also verify forced P3 candidates and avoid bypassing the gate.

## Status meanings

| Status | Meaning |
|---|---|
| `source_backed` | Candidate agrees with P3 applicable version, stored wording, source metadata and official-documentary evidence recorded by P3. |
| `provisional` | P2 record matches stored text/source but lacks P3 version history. |
| `rejected` | Invalid identity, wording, metadata, version or an explicitly inapplicable provision. |
| `insufficient` | Verification not established (e.g. missing source, unavailable database/ledger, non-official copy, withheld wording). |
| `context_only` | Graph-only node, not article wording. |

`eligible_for_grounding` is eligibility for further consideration as a corpus-backed source, not an answer decision. `legal_evidence_verified` and `relevance_verified` remain false, and `human_review` is `not_established`. A high search score is not evidence of applicability or relevance. URLs are checked against stored provenance, not fetched or independently authenticated. No general claim that all relevant law is present, no legal sign-off, no automatic conflict resolution. Unknown dates and missing replacement articles are not evidence of nonexistence. The strict eligibility rule may exclude many P2-only articles; measure coverage before adopting it. Graph relation metadata is retained as reported by the existing graph expansion, not independently validated. Foreign-law routing remains P5's existing responsibility; this stage is not an out-of-scope classifier.

## Run from the project root (PowerShell)

```powershell
python -m pytest tests/test_evidence_verifier_week5.py -q --tb=short
python -m pytest tests/ -q --tb=short
python -m eval.independent.validate_questions --check-frozen
$env:JURIDEAZOR_SEARCH_METHOD = 'bm25'
python -m src.search.evidence_search "Quelle etait la duree legale du travail par semaine ?" --date 1995-03-15 --k 5
```

The explicit date selects tracked versions. Without `--date`, existing undated retrieval is preserved; verification uses today's date. BM25 smoke test avoids model downloads; Hybrid can be tested with the existing local E5 model. The tool returns candidates and trace in JSON, not a legal answer. `api_calls=0` refers to LLM calls; E5 may require a local model or download if not cached.

## Verification evidence

Synthetic SQLite fixtures use the actual shared DDL and actual P3 functions. Tests cover identity, same article number across texts, version dates, repeal boundary, missing history, missing/incorrect source, wording, metadata, database failure, graph context, and actual BM25 retrieval invoking the verifier. These are engineering tests, not an independent legal benchmark. The source ZIP lacks the real DB, graph CSV, chunks and P3 evidence ledgers, so the full project suite and real corpus smoke test must be run by P4. No Groq API calls were made. No independent human review is claimed. Do not overwrite historical evaluation outputs.

# P4 Week 5 — Optional P5 review boundary (Stage 4)

## Purpose

This adapter is additive. It imports the existing P4 evidence/grounding and P5
`build_prompt` interfaces, not the model endpoint. It does not alter the legacy
P5 chain, thresholds, corpus, frozen evaluation, or ranking. Its output is a
review packet, not a legal answer or approval to call the model.

## Usage

```powershell
python -m src.rag.grounded_review "Quelle est la duree legale du travail le 15 mars 1995 ?"
python -m src.rag.grounded_review "Article 22 : duree du travail" --date 2026-12-11
python -m src.rag.grounded_review "Quels droits selon le Code du travail francais ?"
python -m pytest tests/test_grounded_review_week5.py -q --tb=short
```

The first example checks date propagation; a prompt is not guaranteed because
ranking and the existing grounding policy still determine the handoff.

## Contract

- ISO and French full calendar dates, including accented month names and `1er`,
  are recognized. Invalid, conflicting, multiple point dates, recognized
  intervals and slash dates require review before retrieval. Year-only requests
  retain the existing P5 convention. The parser is not comprehensive: relative
  dates, other languages, and all possible interval forms are not resolved.
- The packet preserves routing, date resolution, ranked verification trace,
  graph context, and temporal facts, without treating graph context as wording.
- Lexical token overlap is an explanatory diagnostic only. It does not change
  rank, calibrate a threshold, establish relevance or prove entailment.
- Only `ready_for_p5_review` with a consistent handoff may create a preview.
  Each candidate is reverified against P3/SQLite immediately before building
  the prompt, with exact citation/version/date identity and source citations.
  Ambiguous bare article numbers across laws are blocked at this boundary.
- P5's real `build_prompt` is used, with version dates and full citation IDs
  and provenance appended. No unverified graph facts are inserted. No model
  call or cache access is performed. `answer` is null; `answer_approved` and
  `relevance_verified` are false in every result.
- All other statuses leave `prompt_preview` null. Specialized graph/hierarchy
  requests remain delegated, rather than silently invoking the legacy chain.

## Observed baseline and dependencies

The user's Stage 3 run on 2026-12-11 (commit d56ce6b) reported 290 passing tests,
unchanged frozen inputs, and equal V1/Week 5 handoff counts: 3 matching, 1
unexpected, 3 answerable with no handoff, 3 NONE without handoff. The 10-question
set is now a regression set, not a fresh independent test. IQ02's wrong handoff
persists; the replacement provision is absent from the corpus. IQ08 and IQ09
lack version history; IQ09 also has a ranking problem. IQ10 requires separate
roles for repeal evidence (Article 72) and applicable rule evidence (Articles
73 and potentially 73-4); no current 15-month cap follows from the old text.
Do not modify the frozen gold labels. The original `articles` table is not a
consolidated legal register; the version table takes precedence. Article 73-4
is already searchable via the version-aware path (EV01), despite absence from
the original articles/chunks. P1/P2/P3 should coordinate ingestion, structuring,
and temporal coverage under the data contract. These are dependencies, not
proof that a particular teammate violated their original assignment.

## Test evidence and limitations

30 new engineering tests; 102 focused tests passed in the preparation
container (Stage 1–4 and six legacy abstention tests). Includes synthetic SQLite
verification at the P5 prompt boundary. The archive has no production database,
corpus, model or config; full suite and real-corpus preview must be run locally.
No ranking improvement or end-to-end legal-answer quality claim is made.
Actual activation in P5 requires agreement with P5 and team leader. The current
P5 default path and its answer verification are untouched.

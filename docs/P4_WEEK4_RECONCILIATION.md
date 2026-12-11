# P4 Week 4 - Evaluation reconciliation

Date: 2026-12-11

## Retrieval metric reconciliation

| Corpus | Dev Hit@5 | Test Hit@5 | Overall Hit@5 |
|---|---:|---:|---:|
| Original static corpus | 9/10 | 10/10 | 19/20 (95%) |
| Temporal corpus | 8/10 | 8/10 | 16/20 (80%) |

Hit@5 is the proportion of answerable questions with at
least one expected citation among the first five results.

Recall@5 is the macro-average fraction of expected
citations retrieved among the first five results.

These metrics coincide for single-reference questions.
The three lost hits are Q008, Q012 and Q020, whose
expected original articles were repealed.

There were no NONE questions in this 20-question benchmark.
Abstention correction does not explain the 95% to 80% change.

## Frozen independent baseline

Freeze commit: a13ec27
Evaluation commit: ea35473
Results commit: f7ee460

| Metric | Hybrid | Hybrid + Graph |
|---|---:|---:|
| Hit@5 | 71.43% | 71.43% |
| Recall@5 | 71.43% | 71.43% |
| Full Hit@5 | 71.43% | 71.43% |
| MRR@5 | 0.642857 | 0.642857 |
| Correct NONE abstentions | 3/3 | 3/3 |
| Answerable abstentions | 3/7 | 3/7 |
| Graph-only evidence | 0 | 52 |

See eval/p4/week4_independent_per_question.csv for ranks
and individual abstention decisions.

Graph expansion added evidence but did not demonstrate
better citation ranking in the baseline evaluation.

The frozen questions have now been inspected.
Later runs are regression evaluations, not independent tests.

## Development experiment

14 questions: 10 original development questions and
4 separately created NONE questions.

| Metric | V1 RRF | V2 RRF + E5 | V3 Semantic reranking |
|---|---:|---:|---:|
| Correct citation acceptance | 6 | 7 | 8 |
| Correct NONE abstentions | 4 | 4 | 4 |
| Wrong acceptance | 0 | 1 | 0 |
| False citations on NONE | 0 | 0 | 0 |
| Answerable abstentions | 4 | 2 | 2 |
| Correct decisions | 10/14 | 11/14 | 12/14 |

V3 experimental thresholds: RRF >= 0.032 and E5 >= 0.85.
These thresholds were explored on development data.
No independent generalization claim is made.

Q001 remains a retrieval failure.
Q008 has an obsolete expected citation and incomplete
replacement-text coverage.

## Test count reconciliation

| Scope | Passed | Failed | Evidence |
|---|---:|---:|---|
| Historical P3 Linux run | 59 | 0 | P3_WEEK3_DELIVERY.md |
| Historical integrated P3 run | 82 | 3 | P3_WEEK3_DELIVERY.md |
| Reported historical result | 116 | Unknown | Original evidence not located |
| Initial Week 4 integration | 192 | 7 | Windows pytest run |
| Corrected integration | 199 | 0 | 36be7b9 |
| Graph deduplication | 200 | 0 | 192a6ae |
| Multi-text and SQLite integration | 202 | 0 | 8374150 |
| Retrieval relevance signals | 203 | 0 | 0e5e065 |

Latest verified full-suite run before the V3 implementation:
203 passed, Windows, Python 3.12.10, pytest 8.3.3.

The reported 116-test result cannot be reconciled conclusively
without the original command, commit and execution log.

## Reference review

- Original reference mappings recorded: 20/20.
- AI-assisted documentary review: 5/20.
- Four confirmations and one correction required.
- Independent human sign-off documented: 0/20.
- Human review pending: 20/20.

AI-assisted review is not human sign-off.

## Remaining limitations

- Incomplete historical and multi-text corpus coverage.
- Missing Ordonnance 97-03 Article 2.
- Historical evidence retrieval needs further development.
- Independent validation of V3 is pending.
- Software tests do not certify legal accuracy.

## Experimental V3 implementation

The semantic relevance decision module was implemented
separately from the production retrieval pipeline.

Focused tests: 12 passed.
Full test suite: 215 passed in 10.48 seconds.

Environment: Windows, Python 3.12.10, pytest 8.3.3.

The module remains experimental. Passing software tests
does not establish independent retrieval performance
or legal correctness.

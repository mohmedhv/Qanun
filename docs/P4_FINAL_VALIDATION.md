# P4 - Final Week 4 and Week 5 Validation

## Integration
- Integrated commit: 5c7efe2.
- Full regression suite: 366 passed.
- Frozen independent benchmark: unchanged.
- Independent source reviews preserved.

## Post-ingestion evaluation
- Answerable Hit@5: 5/7.
- Expected source-backed references: 3/7.
- Matching handoffs: 1/7.
- Unexpected handoffs: 1/7.
- NONE false handoffs: 0/3.

## Week 4 recalibration
- Development questions: 10.
- Additional negative examples: 4.
- Original threshold: 0.03278688524590164.
- Experimental threshold: 0.03225806451612903.

On the updated development corpus:

| Metric | Original | Experimental |
|---|---:|---:|
| Supported acceptance | 66.67% | 100% |
| Unsupported rejection | 100% | 80% |
| Balanced accuracy | 83.33% | 90% |

## Technical decisions
- Retain the original production threshold.
- Record the experimental threshold without adopting it.
- Do not tune on frozen independent questions.
- Preserve conservative evidence verification.
- Do not promote unrelated lower-ranked candidates.
- Preserve explicit temporal version requirements.

## Known limitations
- Q004 and CAL-N03 have identical RRF scores despite
  different relevance labels.
- RRF scores alone cannot establish legal relevance.
- IQ03 and IQ04 expose equal-score ranking ambiguity.
- IQ02 remains limited by missing temporal version coverage.
- Post-ingestion comparisons involve changed corpus hashes
  and different run dates.
- Answer-level correctness is not established by P4
  evidence verification.

## P4 delivery
Core retrieval, temporal search, abstention, evidence
verification, citation traceability and evaluation
are implemented.

Remaining quality limitations are documented.
No unsupported improvement claims are made.

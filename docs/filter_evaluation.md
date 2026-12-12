# Filter evaluation

## Annotation and limits (2026-12-12)

The 32 labels are a Codex-assisted first pass and need independent human verification before these figures are treated as gold-standard results. “Relevant” means the operative provisions regulate work/employment, labor relations, or worker social insurance; a mention of the labor ministry in a budget-transfer decree is not enough. The `yes` labels are Law 90-11 and the two social-security instruments (`decret-executif-26-258` and `decret-executif-26-257`).

The requested eight-issue enriched sample could not be assembled from the local corpus. Only JO issues F2026052–F2026057 are present, and after removing overlap with the 30-row random sample only two records remained. Both are labeled `no`, so the enriched sample has no positive examples and its precision/recall are `n/a`.

An AI-assisted review of five rows recorded 4/5 agreement; decree 26-268 is the borderline disagreement. This is not independent human verification. Use `eval/filter_recheck_5_human_handoff.csv` for a fresh review; it omits the initial and AI labels and leaves space for an official source reference. The reviewer should read the full text, not only the 300-character excerpt. The metrics below remain preliminary until a human reviewer completes the handoff and the disagreement is adjudicated.

Labeled texts: 32
Relevant texts: 3

| Threshold | TP | FP | FN | TN | Precision | Recall |
|---:|---:|---:|---:|---:|---:|---:|
| 1 | 3 | 8 | 0 | 21 | 0.273 | 1.000 |
| 2 | 3 | 3 | 0 | 26 | 0.500 | 1.000 |
| 3 | 2 | 2 | 1 | 27 | 0.500 | 0.667 |
| 4 | 2 | 1 | 1 | 28 | 0.667 | 0.667 |
| 5 | 1 | 0 | 2 | 29 | 1.000 | 0.333 |
| 6 | 1 | 0 | 2 | 29 | 1.000 | 0.333 |

**Warning:** Fewer than 5 relevant texts were labeled; precision and recall are not meaningful.

## By sample (threshold 3)

| Sample | Labeled | Relevant | Share relevant | TP | FP | FN | TN | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| enriched | 2 | 0 | 0% | 0 | 0 | 0 | 2 | n/a | n/a |
| random | 30 | 3 | 10% | 2 | 2 | 1 | 25 | 0.500 | 0.667 |

Precision depends on how many relevant texts a sample contains, so figures of the random and the enriched samples are not comparable with each other; the random sample is the unbiased one.

## Errors at threshold 3

### False Positive
- `decret-executif-26-268` — Décret exécutif n° 26-268 du 8 Safar 1448 correspondant au 23 juillet 2026 portant création de l'agence nationale pour la maîtrise de l'énergie et l'efficacité énergétique et fixant ses missions, son organisation et son fonctionnement. ————
- `decret-presidentiel-26-244` — Décret présidentiel n° 26-244 du 14 Moharram 1448 correspondant au 29 juin 2026 portant transfert de crédits, au titre du budget de l'Etat, mis à la disposition du ministre du travail, de l'emploi et de la sécurité sociale. ————

### False Negative
- `decret-executif-26-257` — Décret exécutif n° 26-257 du 30 Moharram 1448 correspondant au 15 juillet 2026 modifiant et complétant le décret exécutif n° 15-289 du 2 Safar 1437 correspondant au 14 novembre 2015 relatif à la sécurité sociale des personnes non salariées exerçant une activité pour leur propre compte. ————

Note: the threshold is chosen on the labeled sample, so these figures are optimistic; a second person must re-check 5 labels.

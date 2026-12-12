# P3 Week 5 temporal evidence handoff

Integration base: main at `85bb5d6523137a7df9902af444512b3ea89c3403`. The initial tests and controlled before/after grounding runs used `92e2d96da5bc9bad0535799ef795719d5a9772d6` on 12 December 2026. The intervening main commit changed documentation and human handoff files. The evaluated program, database and frozen inputs are identical across the two base commits. Mohamed’s P1 ingestion commit `bee05d0` had already restored the two supplemental articles and their chunks. Independent review commit `21a429a` and the integrated CSVs record Hiouel Mohamed on 11 December, with 19/19 wording agreements and 20/20 confirmed references. The December 12 documentary checks are separate. Mohamed also confirmed the strict official-JO confidence rule on 12 December. Earlier test results and sign-offs refer to the material available on their respective dates.

## Corrections and sources

| Provision | Stored interval (inclusive) | Finding and official evidence |
|---|---|---|
| Law 90-11, art. 15 (IQ09) | 1990-04-27 to open, ID 55 | All three original paragraphs match the article record, including the apprenticeship exception, legal guardian’s authorization and the restriction on hazardous work for minors. [JO 17/1990, printed p. 490, PDF p. 4](https://www.joradp.dz/FTP/Jo-Francais/1990/F1990017.pdf#page=4) |
| Law 90-11, art. 68 (IQ08) | 1990-04-27 to open, ID 56 | All three original paragraphs match the article record, including written resignation and notice governed by collective instruments. [JO 17/1990, printed p. 493, PDF p. 7](https://www.joradp.dz/FTP/Jo-Francais/1990/F1990017.pdf#page=7) |
| Law 90-11, art. 72 | 1990-04-27 through 1994-06-02, ID 3 | The wording is on printed p. 494. Art. 35 of DL 94-09 expressly repeals it. Art. 36 provides for publication. JO 34 was published on June 1, making June 3 the first repealed day under the project's Alger convention. The article loader's default had left the base row in force. Both the article status and its end date now reflect the repeal. [Original, PDF p. 8](https://www.joradp.dz/FTP/Jo-Francais/1990/F1990017.pdf#page=8) · [JO 34/1994, p. 6](https://www.joradp.dz/FTP/Jo-Francais/1994/F1994034.pdf#page=6) |
| Ordonnance 97-03, art. 2 (IQ02) | 1997-03-12 to open, ID 57 | Art. 2 gives the ordinary 40-hour week. Art. 9 expressly delays commencement by two months from publication on January 12. P1’s restored text and both paragraphs match. The version belongs to the ordonnance’s own article ID. [JO 3/1997, arts. 2 and 9, p. 7](https://www.joradp.dz/FTP/Jo-Francais/1997/F1997003.pdf#page=7) |
| Law 90-11, art. 73-4 | ID 18 from 1991-12-27 through 1996-07-11. ID 12 from 1996-07-12 to open. | Law 91-29 art. 3 begins on printed p. 2167. The whole inserted art. 73-4 is on printed p. 2168, PDF p. 8. The old anchor was PDF p. 4. Ord. 96-21 art. 9 supplies the replacement. Both rows retain their IDs, wording and intervals. The restored article and chunk match ID 12. The page correction postdates Mohamed’s review. [JO 68/1991, printed p. 2168](https://www.joradp.dz/FTP/Jo-Francais/1991/F1991068.pdf#page=8) · [JO 43/1996, p. 7](https://www.joradp.dz/FTP/Jo-Francais/1996/F1996043.pdf#page=7) |

For the 1990 law, art. 158 provides for publication. For texts without a special effective-date clause, P3 follows Civil Code art. 4 as applied in Alger, allowing one full intervening day after publication. Other districts depend on receipt of the issue. The 97-03 timeline uses its express commencement clause. [Law 90-11, p. 501](https://www.joradp.dz/FTP/Jo-Francais/1990/F1990017.pdf#page=15) · [Official SGG guide, printed pp. 5 and 48](https://www.joradp.dz/TRV/F2024G02.pdf#page=49)

The 79 recorded amendments contain no change targeting arts. 15 or 68. The Labour Ministry’s consolidated text supports the same wording. The published 1991 corrigendum corrects art. 18. Open intervals express the latest documented wording within this corpus. The contract permits an initial version for an unamended provision. P4 requires that row before it can establish temporal applicability. [Data contract](data_contract.md) · [Labour Ministry text](https://www.mtess.gov.dz/fr/loi-n-90-11-du-21-avril-1990-relative-aux-relations-de-travail-page-488-rectificatif/) · [JO 38/1991, printed p. 1201](https://www.joradp.dz/FTP/Jo-Francais/1991/F1991038.pdf#page=13)

## Integration and validation

- Shared SQLite database: 160 articles, 162 chunks, 55 version rows for 33 distinct provisions, 79 amendment verification rows. The 52 existing version identities and intervals survive. The loader projects documented terminal repeals onto existing article rows. This also corrects the same stale status for arts. 22–26. Art. 87 bis has a repeal timeline and no base article row to project. Both build commands load the same six application tables.
- The new initial-version source records contain the paragraphs, official page, commencement reference and date. The verifier checks approved wording and metadata. A second load is idempotent and an ID collision with another article fails transactionally.
- The original suite passed 398 tests on this checkout before the patch. The corrected suite passed 405, including 31 targeted P3, P1 ingestion and P4 verifier tests. The one warning was a Starlette test-client deprecation. Both source validators, SQLite integrity/foreign keys and the independent-question freeze check passed. The 159 provisions of Law 90-11 include the supplemental article 73-4. The generic sequential article-number checker cannot validate a partial ordonnance starting at Article 2. The manifest-aware validator checks both supplements.
- Reproduce from the repository root with the project's Python dependencies. The evidence evaluator writes a new report and refuses to overwrite an existing one.

```bash
python -m src.versions.rebuild_db
python -m src.structuring.validate
python -m src.versions.validate_versions
python -m pytest tests -q
python -m eval.independent.validate_questions --check-frozen
python -m eval.p4.evaluate_grounding_week5 --output eval/p4/week5_grounding_local_rerun.json
```

## P4 grounding rerun

Ran all 10 frozen questions locally with P4’s existing hybrid method and confidence settings, using intfloat/multilingual-e5-small at revision `614241f622f53c4eeff9890bdc4f31cfecc418b3`. All protected hashes stayed stable throughout the run. There were zero LLM calls. The same evaluator and model on baseline `92e2d96` found the expected source-backed evidence for 3/7 answerable questions. On this change it found 6/7. The three gains were IQ02, IQ08 and IQ09. The number of correct handoffs stayed at one. P4 handed off the full expected reference for IQ01 and an unexpected reference for IQ02. The three no-answer cases had zero false handoffs.

| Question | What actually happened |
|---|---|
| IQ08 | Art. 68 ranked first and passed source verification. Its score fell below the existing development threshold. |
| IQ09 | Art. 15 ranked second and passed source verification. The first result lacked verified evidence, so P4 withheld the handoff. |
| IQ02 | Ord. 97-03 art. 2 ranked second with verified evidence. P4 handed off art. 143 instead. |
| IQ10 | The expected reference was absent from the top five. P4 withheld the handoff. |

The remaining ranking and handoff findings go to P4. Historical benchmark reports, retrieval thresholds, graph snapshot and frozen labels are preserved. [Machine-readable run](../eval/p4/week5_grounding_after_p3_temporal.json)


## Changed paths

| Purpose | Files |
|---|---|
| Rebuild, load, citations and integrity | `src/common/build_all.py`, `src/versions/load_versions.py`, `src/versions/rules.py`, `src/versions/validate_versions.py`, `src/versions/extend_week3_timelines.py` |
| SQLite and version sources | `data/db/qanun.db`, `data/version_seed/verified_initial_versions.json`, `data/version_seed/p3_seed.json`, `data/version_seed/p3_week3_evidence.json` |
| Corrected 73-4 source anchors and derived audit | `P3_Modified_Articles.csv`, `data/interim/amendment_audit.csv`, `data/week3/full_wording_review.csv`, `data/week4/wording_review.csv` |
| Tests | `tests/test_p3_week5_temporal.py`, `tests/test_p3_rebuild_and_audit.py`, `tests/test_p3_week4_rules.py` |
| Run evidence and documentation | `eval/p4/week5_grounding_after_p3_temporal.json`, `docs/P3_WEEK5_TEMPORAL.md`, `docs/P3_WEEK4.md`, `docs/FINAL_DELIVERY_STATUS.md`, `docs/AI_USAGE.md` |

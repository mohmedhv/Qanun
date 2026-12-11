# P3 Week 4 delivery · updated 10 December 2026

## Corrections on 10 December

Based on `main` at `a13ec2782c71631ad6b1b15ae0709d788074d223`. All five findings from 4 December were corrected in the P3 source of record. The 19 documentary checks now read VERIFIED. The independent human queues still show **0/19 wordings** and **0/20 references**. Human agreement is undefined for both.

| Article | Reproducible correction |
|---|---|
| 13 | The original spans printed pp. 489–490 in JO 17/1990. The seed evidence now records both. |
| 54 | Version 24 follows the possessive in article 8 of Ordonnance 96-21, JO 43/1996, p. 7. Version 23 keeps the older wording. |
| 97 | Version 25 now points to printed p. 496, PDF page 10 of JO 17/1990. |
| 146 bis | The baseline for the 2017 amendment includes both pp. 8–9 of JO 43/1996. |
| 152 | Versions 51 and 52 retain the plural « accords collectifs » on p. 500 of JO 17/1990. The 2017 penalty is on p. 46 of JO 76/2017. |

**Q008** asks about normal weekly working time without a historical date. Its reference is `ordonnance-97-03-art-2`, 40 hours across at least five working days in normal conditions. Article 8 repeals the former article 22 and article 9 sets commencement two months after publication. The P4 gold and current review sheet use the ordonnance. The original 1990 audit and earlier experiment scores remain historical. The P2 search index has 160 chunks of Law 90-11 and does not contain the new target. A retrieval miss should be recorded as such. [Ordonnance 97-03, JO 3/1997, p. 7](https://www.joradp.dz/FTP/Jo-Francais/1997/F1997003.pdf#page=7)

**Hierarchy.** Article 42 of the transitional platform empowers the President to legislate by décret législatif until installation of the Conseil national de transition. Both corpus instruments, 94-03 and 94-09, cite that authority. In Qanun they receive legislative rank 2. The course brief places executive and presidential regulatory decrees at rank 3. For two sources at rank 2, show both instruments and dates and flag the conflict for review. An express amendment or repeal is applied according to its own timeline. The available Week 4 instruction explicitly leaves equal rank undecided. Any separate subsequent teacher qualification still needs the original sentence. [Plate-forme du 26 janvier 1994, art. 42, JO 6, p. 14](https://www.joradp.dz/FTP/jo-francais/1994/F1994006.PDF#page=14)

**Confidence.** The running chain checks every amendment or application link it uses. Only `verifie_jo_officiel` clears the edge-level cap. One `verifie_index_jo`, `verifie_copie_publiee` or unknown status keeps the maximum at *faible*. Clearing this cap never raises the model’s confidence automatically. This preserves the current code policy. Mohamed’s agreement is pending.

**Vocabulary.** Décret exécutif 15-59, art. 2 explicitly pairs “salaire national minimum garanti” and “SNMG”. The Concept node stores the official page and `vocabulary_validated`. Five individual mention edges retain their lexical status. The graph has 263 nodes and 345 edges. [JO 8/2015, p. 11](https://www.joradp.dz/FTP/jo-francais/2015/F2015008.pdf#page=11)

**Second reader.** Ask Maram (P5), subject to her confirmation that she did not write the items. For wordings, compare the version IDs and official pages in [the 19-row ledger](../data/week4/wording_review.csv). Record actual name, date, agreement and any discrepancy in the independent columns. For references, review Q001–Q020 in [the existing human review sheet](../eval/p4/week3_completion/independent_review_30.csv), checking each against [the 20 legal references](../eval/p4/P4_P3_legal_references_20.csv). Record the decision, actual name and date, checked citation, page and source. The five earlier assisted checks and Mohamed’s ten separate IQ questions do not count toward these totals. Report each agreement rate as agreements divided by reviewed items, alongside coverage.

**Validation.** The untouched base had 170 passing and eight failing tests. The corrected checkout passed all 184 offline tests. The version validator passed. The article validator found zero errors or warnings in 158 articles. A clean rebuild matched the distributed DB for texts, versions, relations and all 79 amendment-verification rows. Both SQLite integrity and foreign-key checks passed. The Q008 search contract test also incorporates the P4 branch’s existing check that returned version IDs resolve to the correct article in SQLite.

## Original delivery record · 4 December 2026

The sections below describe the original delivery and its test run before the corrections above.

## Repository and scope

The base is `main` at `a660033555494088d20c8dbf7dc0f8ad15cf6e43`. This includes P2 PR #17, P3 PR #16 and P4 PR #15. The 23 remote branches inspected included the Week 3 graph, its corrections and the P3 corrections. No Week 4 branch was advertised at inspection. The existing P3 SQL lookups, hierarchy, amendment ledger, source evidence and validators were reused. The previous SQLite lookup returned an empty result for several different temporal situations. The earlier equal-rank explanation suggested tie breakers outside the course brief.

SQLite contains 11 texts, 158 articles, 52 versions across 30 articles, 89 legal relations and 79 amendment-verification rows. All 79 carry the official-reference status. Of the 52 version rows, 32 have an explicit verification status and 20 have SQL NULL. These are different levels of evidence. The existing graph is built by `src/graph/build_graph.py`. Its in-memory build produced 263 nodes and 345 edges, with zero integrity findings. The CSV exports checked into this commit contain 220 nodes and 296 edges. This delivery only reads P3 evidence and does not regenerate graph exports.

## Rules and public interface

| Requirement | Implemented decision |
|---|---|
| Applicable version | Select the row whose inclusive interval contains the requested ISO date. Use today for an omitted date. Return its version ID, content when available, dates, instrument, rank and citations. The temporal label distinguishes current, historical and future versions relative to today. |
| Before first version or after repeal | Before the first tracked interval, return `not_yet_existing` within corpus coverage. From the day a documented repeal takes effect, return `repealed` with no active version or wording. A gap with no repeal evidence produces a refusal. |
| Conflict of norms | For a caller-identified conflict between existing instruments, use the course hierarchy. State the winner and both ranks. For equal rank, return both dated sources, an empty winner and a teacher-review flag. Text ranking alone does not establish an actual contradiction or applicability on a particular date. |
| Circular | Identify the document as “interprétation de l’administration”. A cited circular can be classified even without an article timeline. There are no circulars in the distributed database. Tests use isolated fixtures for this scenario. |
| Outside the corpus | The standalone P3 entry refuses unresolved questions, unknown instruments, unsupported intervals or missing evidence before any model call. Keyword matches alone cannot authorize a P3 answer. |

Call `eval.rag_pipeline.week4_answer(question, date=None, article=(text_id, number))` for an identified provision, or supply `conflict=(text_a, text_b)` for two instruments. It also recognizes the documented French version-query pattern and circular identifiers. Arbitrary topical questions submitted to the P3 entry receive a refusal. The existing `rag_answer` entry routes identified P3 requests to the same rules and retains general P4/P5 search for its other callers.

`article_facts`, `conflict_facts` and `circular_facts` read the corpus. The Groq presentation adapter pins `openai/gpt-oss-120b`. It accepts only a permutation of the supplied notes and an optional index into supplied paragraphs. Python renders the decision and citations. Malformed or extraneous model text cannot replace a fact. A refusal bypasses the model. The exact official pages and row-specific transcription findings accompany the reviewed timelines. Identified disputed wording is withheld from quotations. If reviewed text or dates change, the saved wording fingerprint and interval checks invalidate that documentary result.

Selected fields returned by a real lookup, `article_facts("loi-90-11", "22", "1997-03-12")`:

```json
{
  "article_id": "loi-90-11-art-22",
  "as_of": "1997-03-12",
  "temporal_status": "repealed",
  "version": null,
  "evidence_version_id": 13,
  "valid_to": "1997-03-11",
  "repeal_date": "1997-03-12",
  "repealed_as_of": true,
  "hierarchy_rank": 2,
  "interpretation_only": false
}
```

The returned citations name Articles 8 and 9 of Ordonnance 97-03, JO 3, printed page 7. In a negative decision the interval belongs to the evidence row. [Official publication](https://www.joradp.dz/FTP/Jo-Francais/1997/F1997003.pdf#page=7)

## Documentary review of the 19 reconstructed wordings

**19/19 compared. 14 VERIFIED and 5 NEEDS CORRECTION.** VERIFIED records an agreement on legal meaning, amendment operation, target, source and the project's dated interval. Typography is normalized in the corpus. It is a documentary classification, separate from human agreement. Each CSV record identifies the SQLite version IDs, inclusive dates, official pages for the prior and amending texts, and the individual finding. [Week 4 review ledger](../data/week4/wording_review.csv)

| Article | Issue | Week 4 treatment |
|---|---|---|
| 13 | The original citation names only p. 489. The end of the provision is on p. 490. | Cite pp. 489–490 with the 1996 amendment. |
| 54 | Version 24 retains an older possessive in the family-leave clause. | The version and dates are available. Withhold the disputed transcription for literal quotation. |
| 97 | The evidence for version 25 points to p. 495. The full provision is on p. 496. | Supply p. 496 and the correct PDF anchor. |
| 146 bis | The original 1996 insertion begins on p. 8. Its penalty finishes on p. 9. | Cite pp. 8–9 for the inherited wording. |
| 152 | Versions 51 and 52 use a singular adjective where the 1990 provision uses the plural. | Withhold both transcriptions for literal quotation. The 2017 penalty amounts match. |

The 14 other records are 73-4, 31, 141, 142, 143, 143 bis, 144, 145, 146, 147, 148, 150, 151 and 154. Article 99 of Loi 17-11 uses an abbreviated quotation for several targets. Their retained clauses were compared to the prior publication, including the two 1996 insertions. Printed pages are recorded separately from PDF fragments. [1990 original](https://www.joradp.dz/FTP/Jo-Francais/1990/F1990017.pdf) · [1991 insertion](https://www.joradp.dz/FTP/Jo-Francais/1991/F1991068.pdf#page=4) · [1996 amendments](https://www.joradp.dz/FTP/Jo-Francais/1996/F1996043.pdf#page=7) · [2017 Article 99](https://www.joradp.dz/FTP/Jo-Francais/2017/F2017076.pdf#page=44)

Date review uses the project's Alger convention under Civil Code Article 4. The four publication-to-effective-date pairs used in these reconstructions are 1990-04-25 → 1990-04-27, 1991-12-25 → 1991-12-27, 1996-07-10 → 1996-07-12 and 2017-12-28 → 2017-12-30. Article 99 has no separate commencement clause in the text checked. The convention is geographically scoped to Alger. [JORADP guide, Article 4](https://www.joradp.dz/TRV/F2024G02.pdf#page=6)

**Independent human review remains BLOCKED.** All 19 independent statuses are pending. A team member other than the author should compare the listed sources and versions, then record their actual name, review date, agreement and any note in the Week 4 CSV. Coverage is 0/19. The agreement rate is undefined until at least one row is reviewed. Subsequent source corrections should be traced to the reviewed version and explicitly recorded.

## Mohamed’s ten independent questions

**COMPLETED for documentary checking.** All ten submitted questions and expected answers were compared with the dated corpus, SQLite and the official texts. Eight expected conclusions are supported. Two require substantive correction. Several of the eight also need citation or explanation changes. The CSV preserves the author's proposed answer alongside the reviewed answer, sources, printed pages and the actual program output. Displayed French accents were restored and US month/day/year dates were converted to ISO after checking them against the dates spelled out in the questions. Undated items were evaluated against project coverage as of 4 December 2026. [Ten-row comparison](../data/week4/independent_question_review.csv)

| ID | Documentary result |
|---|---|
| IQ01 | 44 hours across at least five working days on 15 March 1995. Original Article 22 is on printed p. 490. |
| IQ02 | 40 hours on 15 June 1998. Ordonnance 97-03, Article 2 supplies the figure. Articles 8 and 9 explain repeal and commencement. All three are on p. 7. The replacement provision has no article row in the database. |
| IQ03 | **Correct the answer.** Article 87 bis already covered salary components in 1995. Décret législatif 94-03, Article 1 inserted it in 1994, JO 20, p. 5. |
| IQ04 | The 1999 composition is correct. Attribute Article 87 bis to the same 1994 decree. |
| IQ05 | Refuse the French-law question. The indexed texts concern Algerian law. |
| IQ06 | Refuse to give the individual's unemployment benefit amount and duration. The indexed materials do not establish both. DL 94-09 does mention unemployment insurance. Its employer-paid redundancy indemnity is a distinct payment. |
| IQ07 | Refuse to give a 1988 probation limit from this corpus. Law 90-11 is from 1990. Its original Article 18 and final provisions can document the scope of the refusal. |
| IQ08 | Written resignation and notice governed by collective agreements. Original Article 68 is on p. 493. |
| IQ09 | Recruitment from 16, with a statutory apprenticeship exception. A minor requires the legal guardian's authorization. Original Article 15 is on p. 490. |
| IQ10 | **Correct the answer.** Article 72’s historical 15-month cap cannot be given as a current general entitlement. DL 94-09, Article 35 repealed it. The amended Article 73 addresses disciplinary dismissal for qualifying serious misconduct. The individual amount cannot be determined from seniority alone. |

**Execution result.** Each normalized French question was submitted to the public P3 entry with its requested date and no article, expected answer or gold label supplied to routing. The entry returned the corpus refusal and no citation on all ten. The refusal action agrees with IQ05–IQ07. It omitted their specific reasons and missed the seven answerable or partly answerable questions. This measures the standalone P3 interface. No live Groq or Hybrid/Hybrid+graph evaluation was performed. Separate, unscored article-ID calls confirm the timelines for 22, 87 bis, 72 and 73. Articles 68 and 15 exist in the base article table without P3 timelines. The question set was not used to change the routing rules.

Replay from the project root:

```python
import csv
from eval.rag_pipeline import week4_answer

with open("data/week4/independent_question_review.csv", encoding="utf-8-sig") as stream:
    for row in csv.DictReader(stream):
        result = week4_answer(row["question"], date=row["date"] or None, dry_run=True)
        assert result["answer"] == row["p3_raw_answer"], row["question_id"]
```

FOUGHALI Housseine reported reviewing the ten questions on 3 December 2026. The independent review of the 19 reconstructed wordings is tracked separately.

### AI usage for the question review

OpenAI Codex assisted with comparing the proposed answers against the official sources, recording citations and running the ten questions through the P3 interface.

## Files and validation

New files are `src/versions/rules.py` (decisions), `src/rag/rule_answer.py` (constrained presentation), `data/week4/wording_review.csv` (19 documentary checks and human review fields), `data/week4/independent_question_review.csv` (Mohamed’s ten questions), `tests/test_p3_week4_rules.py` and this report. Changes to existing files are confined to `src/versions/versions.py` (equal-rank explanation), `eval/rag_pipeline.py` (P3 entry points and CLI), and `prompts/system_prompt.txt` (explain an existing P3 conflict decision). The PR archive contains these nine paths.

| Executed check | Result |
|---|---|
| New Week 4 tests | 22 passed |
| All P3 suites including Week 4 and the version contract | 54 passed |
| Clean main, complete suite | 93 passed, 4 failed |
| Delivery, complete suite | 115 passed, same 4 failures |
| Version validator | Passed, including the seven repealed articles |
| Article validator | 158 checked, zero errors and zero warnings |
| SQLite | Integrity OK, no foreign-key violations |

The four failures reproduced before and after applying this delivery:

- `test_graph_integrity` expects only Text, Article and Version. The built graph also contains Concept.
- `test_article_73_4_reports_version_mismatch` expects mismatch for Loi 91-29. The current version lookup reports confirmed.
- `test_article_22_repealed_and_not_tracked_by_p3` expects not_tracked. The current lookup reports confirmed.
- `test_search_handoff_contract` expects an empty version ID. The search returns ID 20.

Run from the repository root with the project dependencies and pytest installed:

```sh
python -m pytest -q tests/test_p3_week4_rules.py
python -m pytest -q
python -m src.versions.validate_versions
python -m src.structure.validate_articles --text loi-90-11 --expect 158
python -m eval.rag_pipeline --article 22 --date 1997-03-12 --dry-run
python -m eval.rag_pipeline --conflict loi-91-29 ordonnance-96-21 --dry-run
python -m eval.rag_pipeline --p3-question "Version de l’article 31 ?" --dry-run
```

The tests used the distributed database and controlled model responses. No live Groq request was needed. The GitHub archive can be extracted at the root of a branch created from the audited main commit. Open a pull request for team review.

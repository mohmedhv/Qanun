# Semaine 4 — état P1

## Graphe

The current CSV export and generated summary agree: **263 nodes** (179 Article, 1 Concept, 31 Text, 52 Version), **345 edges**, and **0 dangling edges**. The earlier 220-node / 296-edge count in this note was stale; it does not describe the current files. The historical smaller graph snapshots are not the current export.

The status table generated from the checked-in CSVs is in [`graph_summary.md`](graph_summary.md). It can be refreshed with `python -m src.graph.summary --write`.

## Règles et modèle

| Method | Records | Correct | Precision | Recall |
|---|---|---|---|---|
| Rules (P2 parser) | 34 | 34 | 1.000 | 1.000 |
| LLM, strict | 35 | 22 | 0.629 | 0.647 |

les règles ont été écrites sur ces mêmes 34 cas : ce n'est pas un test indépendant.

Lecture des deux lignes demandées : les règles obtiennent 34/34; le LLM strict a 22 correspondances sur les 34 cas de référence (35 sorties, 22 correctes), précision 0.629 et rappel 0.647. Source : `docs/llm_extraction.md`, tableau cité ci-dessus.

## Filtre
- Étiquettes renseignées : 0 sur 30; par échantillon : random = 30.
- Seuil minimal pour calculer les métriques : 20 requis.
- Les métriques restent n/a jusqu’à ce qu’au moins 20 lignes soient étiquetées à la main.
- Source : `eval/filter_labels.csv` et `docs/filter_evaluation.md`.

## OCR

| Page PDF / page JO | CER provisoire | WER provisoire | Relecteur et date, recopiés tels quels | Source |
|---|---:|---:|---|---|
| 2 / 488 | 0,044130 (3 603 caractères) | 0,115966 (595 mots) | Assistant, lecture visuelle; 25/11/2026; à relire | `docs/ocr.md` |
| 3 / 489 | 0,048706 (4 250 caractères) | 0,167894 (679 mots) | Assistant, lecture visuelle; 25/11/2026; à relire | `docs/ocr.md` |
| 15 / 501 | 0,081199 (2 069 caractères) | 0,144578 (332 mots) | Assistant, lecture visuelle; 25/11/2026; à relire | `docs/ocr.md` |

Source des mesures et des cellules de relecture : `docs/ocr.md`, tableau Échantillon OCR : transcription de référence et résultats.

## Questions indépendantes

- Les dix questions fournies par Mohamed dans `data/week4/independent_question_review.csv` ont été transférées avec les réponses relues et la contre-lecture de FOUGHALI Housseine (2026-12-03). Composition : 4 dated, 3 no_answer, 2 direct, 1 combined.
- `python -m eval.independent.validate_questions --final` : 0 erreur; 1 avertissement attendu pour IQ02, qui cite l’article 2 de l’ordonnance 97-03, source officielle hors du graphe. La source est consignée dans la ligne.
- Fichier gelé dans `eval/independent/FROZEN.txt`; contrôler avec `python -m eval.independent.validate_questions --check-frozen`.

## Déclaration de l’IA

Aucune ligne n’a été ajoutée sans confirmation du membre concerné. `docs/P3_WEEK4.md` consigne l’assistance de Codex pour la revue des dix réponses; le journal `docs/AI_USAGE.md` conserve les déclarations confirmées d’Ikram et de Maram. Les membres concernés doivent confirmer leurs propres outil, modèle, usage et dates; le modèle Claude Code de Maram reste à préciser.

## À faire à la main

- Faire étiqueter manuellement les 30 lignes aléatoires; atteindre 20 étiquettes minimum, calculer précision et rappel, puis faire relire un échantillon par une seconde personne. Sources : eval/filter_labels.csv, prompt de semaine 4 et docs/filter_evaluation.md.
- Faire relire les références OCR par un autre membre et consigner son nom, sa date et son taux d’accord.
- Recueillir les déclarations d’usage de l’IA directement auprès des membres avant de modifier `docs/AI_USAGE.md`.

Les étiquettes, la seconde relecture OCR et les déclarations des autres membres nécessitent leurs contributions; aucune n’a été inférée.

# Contrôle des liens `mentions` vers le concept SNMG (P2)

Date : 2026-12-12. Relecteur : Ikram (P2). Vocabulaire du concept : validé par P3 (Mohcen), statut `vocabulary_validated` dans `nodes.csv` (voir `docs/ontology.md`).

Les 5 arêtes `mentions` (Article ou Version → `concept:snmg`) sont créées par une correspondance littérale sur le contenu (`build_graph.py`, `CONCEPT_LEXICON`). P2 a vérifié que, dans chaque cas, l'expression figure bien dans le texte source :

| Nœud source | Expression trouvée | Extrait |
|---|---|---|
| `article:loi-90-11-art-149` | salaire national minimum garanti | … rémunère un travailleur à un salaire inférieur au salaire national minimum garanti ou au salaire minimum fixé par la convention ou l’accord co … |
| `article:loi-90-11-art-87` | salaire national minimum garanti | … Le salaire national minimum garanti (SNMG) applicable dans les secteurs d’activité est fixé par … |
| `version:4` | salaire national minimum garanti | … Le salaire national minimum garanti (SNMG) applicable dans les secteurs d’activité est fixé par … |
| `version:5` | salaire national minimum garanti | … Le salaire national minimum garanti (SNMG) applicable dans les secteurs d'activité est fixé apr … |
| `version:6` | salaire national minimum garanti | … Le salaire national minimum garanti, prévu à l'article 87 ci-dessus, comprend le salaire de bas … |

Résultat : 5 correspondances littérales sur 5 ; aucune fausse correspondance.

Le statut des arêtes reste `lexical_match_unreviewed` : c'est le choix de P3 (le test `tests/test_p3_week4_rules.py` l'exige) car une correspondance de vocabulaire n'est pas un lien juridique vérifié. Ce contrôle ne change donc pas le statut ; il documente que les 5 correspondances sont exactes. Une validation juridique de ces liens avec P3 reste possible si l'équipe le décide.

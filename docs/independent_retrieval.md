# Recherche sur les questions indépendantes

Le fichier gelé `eval/independent/questions.csv` contient 10 questions, dont 3 avec `expected_cite_id=NONE`. La validation `python -m eval.independent.validate_questions --check-frozen` confirme qu’il est inchangé.

## Résultat enregistré par P4

`eval/p4/week4_independent_summary.json` contient un résultat du 11 décembre 2026, exécuté au commit `ea35473018ed7b66d0be81cd2cf6c25c482450ca`. Le jeu correspond au SHA-256 `88e97d9f8664d3de0c20e772453af9812c62d01565466162c8272a250fa6d278`; le seuil calibré sur le jeu de développement était `0.03278688524590164`.

| Métrique | Hybrid | Hybrid + graph |
|---|---:|---:|
| Questions répondables | 7 | 7 |
| Hit@5 | 5/7 (0.714) | 5/7 (0.714) |
| Recall@5 | 0.714 | 0.714 |
| MRR@5 | 0.643 | 0.643 |
| Abstentions correctes sur les 3 questions NONE | 3/3 | 3/3 |
| Précision des refus sur les questions NONE | 1.000 | 1.000 |
| Fausses citations sur les questions NONE | 0 | 0 |
| Questions répondables néanmoins refusées | 3/7 | 3/7 |
| Résultats graph-only (exclus des métriques de citation) | 0 | 52 |

Le graphe n’a pas modifié ces métriques de citation dans cette exécution. Les métriques comptent les citations juridiques; les nœuds graph-only sont exclus. Le seuil a aussi refusé 3 questions répondables sur 7, ce qui constitue un coût de couverture à signaler. Ce test de retrieval ne mesure pas la justesse des réponses du modèle.

## Limites de reproductibilité

Le JSON conserve les empreintes du graphe utilisé lors de l’évaluation. Elles ne correspondent pas aux CSV du graphe présents sur le `main` actuel, qui ont changé depuis; ces chiffres sont donc un résultat historique et ne décrivent pas une nouvelle exécution sur l’état actuel du graphe. Une tentative hors ligne distincte, documentée antérieurement, s’est arrêtée faute du modèle local `intfloat/multilingual-e5-small`; elle n’annule pas le résultat enregistré, mais montre qu’il n’a pas pu être reproduit dans cet environnement.

Les questions gelées ne doivent pas servir à régler un seuil. Toute nouvelle comparaison doit conserver les questions et seuils, enregistrer les empreintes de corpus/graphe utilisées et signaler les différences temporelles. Le benchmark de retrieval reste séparé du scoring des 30 réponses (LLM seul, Hybrid, Hybrid + graph).

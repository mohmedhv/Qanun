# Fusion de P4 semaine 4

Date : 10 décembre 2026. Branche : `week5-patch`.

- Commit avant fusion : `b56b9ddc55e62bb61f7af21e8a82bf2b499622b6`.
- Commit de fusion : `2d86c513d8770cec74e15d507c30a860975f7739` (`7be17ac` inclus).
- Conflits : `tests/test_graph.py` prend la version P4 S4, qui ajoute les vérifications des concepts et des liens `mentions`. `tests/test_graph_answers.py` conserve notre version, car celle de P4 S4 altérait les accents et supprimait les deux tests S3.
- Tests avant : `179/180`, un échec dans `test_search_handoff_contract` (`version_id` vaut `20` au lieu de `None`). Après : `199/199`.
- Graphique avant et après : 263 nœuds (179 Article, 1 Concept, 31 Text, 52 Version), 345 arêtes, 0 arête pendante. Les fichiers CSV et leurs empreintes Git sont inchangés : nodes `dcbb2d0e6cf7bfc574ecb0a6ab04313fdb4f66b1`, edges `43c27e58a9a33dab484ed479a149c503bb543371`.
- Environnement de test : Python 3.14.6 ne fournit pas le pin PyMuPDF 1.24.10 du dépôt. Pour exécuter pytest, PyMuPDF 2.2 a été installé temporairement hors du dépôt; les dépendances du projet n’ont pas été modifiées.

Résultat de la suite: 199/199, commit 2d86c513d8770cec74e15d507c30a860975f7739, 10 décembre 2026

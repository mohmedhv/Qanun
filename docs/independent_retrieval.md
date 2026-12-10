# Recherche sur les questions indépendantes

Le jeu gelé contient 10 questions, dont 3 avec `expected_cite_id=NONE`. Le CSV contient aussi des colonnes supplémentaires, dont `split`; le chargeur accepte également un fichier sans cette colonne. Le fichier des questions n’a pas été modifié.

La commande prévue est :

```powershell
python -m eval.p4.evaluate_week4 --questions eval/independent/questions.csv --out-prefix eval/p4/independent
```

**Résultats non disponibles.** L’exécution hors ligne n’a pas trouvé le modèle local `intfloat/multilingual-e5-small`; elle s’est arrêtée avant la première recherche. Le cache `.npz` ne suffit pas à encoder une nouvelle question, car le moteur charge aussi `SentenceTransformer` pour produire son vecteur. Aucun classement n’est donc publié et `eval/p4/independent_per_question.csv` n’a pas été généré. Aucun appel à une API LLM n’a été déclenché; l’exécution hors ligne n’a pas accédé au réseau.

Le seuil d’abstention doit être fourni au moyen de `--abstention-threshold`. Aucun seuil calibré n’est présent dans le dépôt; les trois décisions d’abstention restent donc non évaluées. Le seuil ne doit pas être ajusté sur ce jeu indépendant.

Pour une exécution complète, il faut rendre le modèle E5 local disponible à l’environnement Python utilisé et fournir un seuil d’abstention calibré sur un jeu de développement. `hit@3` est défini comme la présence d’au moins une citation attendue dans les trois premières citations d’articles juridiques; pour `NONE`, `hit@3` reste vide.

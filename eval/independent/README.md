# Dix questions indépendantes du graphe

Exigence de l'enseignant (retour du 28/11/2026) : 10 questions écrites par un membre qui **n'a pas construit le graphe**, dont des versions en vigueur à une date et 3 sans réponse, pour comparer *Hybride* et *Hybride + graphe*.

## Composition
| Type (`answer_type`) | Nombre | Ce qu'il faut |
|---|---:|---|
| `dated` | 4 | « Que prévoyait la loi sur tel sujet à telle date ? » ; une date entre deux entrées en vigueur ; au moins une question dont la date précède une modification et une dont la date la suit |
| `no_answer` | 3 | une question qui a l'air légitime mais dont la réponse n'est pas dans le corpus (droit étranger ; sujet du travail non couvert, vérifié par recherche dans les 158 articles ; date antérieure à la loi) ; `expected_cite_id` = `NONE` |
| `direct` | 2 | la réponse est dans un seul article |
| `combined` | 1 | la réponse demande deux articles (cite_id séparés par `;`) |

## Comment écrire
1. Sources **primaires seulement** : le Journal officiel de 1990 (`F1990017.pdf`, regarder l'image du PDF, pas seulement l'OCR), le texte WIPO consolidé de 1997 (`data/raw/loi_90_11.txt`), et le texte des lois et ordonnances modificatives dans le Journal officiel. Le fichier des modifications de P3 peut servir à *trouver quel numéro ouvrir*, pas à écrire la question ni la réponse.
2. Ne pas ouvrir `data/graph/`, `eval/p4/` ni les résultats de recherche avant d'avoir écrit les 10 lignes.
3. Écrire comme une personne sans formation juridique ; **ne pas nommer le numéro d'article** dans la question (la recherche doit le retrouver) ; ne pas recopier la phrase du texte.
4. `expected_answer` : une ou deux phrases tirées du texte officiel ; `source` : numéro du Journal officiel et page (ou article WIPO) ; `how_checked` (obligatoire pour `no_answer`) : ce que vous avez cherché pour être sûr que rien ne répond.
   `expected_cite_id` peut viser un article hors du graphe si la réponse s'appuie sur un autre instrument primaire (par exemple `ordonnance-97-03-art-2`). Le validateur le signale comme avertissement, car cet article n'est pas un nœud de recherche du graphe.
5. `author` : votre nom. `derived_from_graph` reste `no`.
6. Donner le fichier à **Mohcem** : il vérifie chaque réponse attendue dans la source, remplit `verifier`, `verified_date` (ISO) et, pour les questions datées, `tracked_by_p3` (`yes`, `no` ou `unknown`). En cas de désaccord, corriger ou remplacer la question ; noter le nombre de désaccords pour le taux d'accord.

## Contrôle et gel
```powershell
python -m eval.independent.validate_questions            # forme du fichier
python -m eval.independent.validate_questions --final    # + vérificateur, date de vérification, tracked_by_p3
python -m eval.independent.validate_questions --freeze   # écrit FROZEN.txt (empreinte SHA-256)
python -m eval.independent.validate_questions --check-frozen
```
Une fois gelé, **personne ne modifie les questions** ni ne règle un système dessus. Les questions `no_answer` ont `expected_cite_id = NONE` : le script d'évaluation de P4 devra les traiter à part (refus attendu).

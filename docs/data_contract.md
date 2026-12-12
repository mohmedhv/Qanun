# Contrat de données Qanun

**État : accepté par l'équipe le 25 novembre 2026. Référence retenue : proposition d'Ikram (P2).**

La base SQLite partagée est `data/db/qanun.db`. Le DDL commun est `src/common/schema.sql`. Les tables sont `texts`, `articles`, `relations`, `chunks` et `versions`.

> P3 Week 2 intégré. Le DDL est dans src/common/schema.sql. Les statuts et le lien CSV–base sont décrits dans [P3_WEEK2_DELIVERY.md](P3_WEEK2_DELIVERY.md).

## Conventions communes

- Les dates sont du texte ISO `YYYY-MM-DD`. `date_signed` est la date de signature; `jo_date` est la date de publication au Journal officiel; `valid_from` est la date d'entrée en vigueur, qui peut être différente de la signature.
- `rank_level` est un entier de 1 à 5 : 1 Constitution, 2 loi, ordonnance ou décret législatif de transition (94-03 et 94-09), 3 décret réglementaire, 4 arrêté, 5 circulaire. Une loi ou ordonnance existante reçoit le niveau 2.
- Les numéros d'article sont conservés en texte, par exemple `33`, `87 bis`, `73-1`. `sort_key` est la partie entière initiale utilisée pour le tri; plusieurs articles peuvent donc partager cette clé.
- `text_id` est en minuscules et stable, par exemple `loi-90-11` ou `ordonnance-96-21`.
- `article_id` vaut `<text_id>-art-<number>`, les espaces du numéro étant remplacés par des tirets. Exemples : `loi-90-11-art-33`, `loi-90-11-art-87-bis`, `loi-90-11-art-73-1`.
- Le statut d'article est `in_force` ou `repealed`. Une abrogation ne supprime pas l'article ni son historique.

## Table `texts`

Une ligne décrit un texte juridique.

| Colonne | Type | Règle / sens |
|---|---|---|
| `text_id` | TEXT, clé primaire | Identifiant canonique en minuscules |
| `type` | TEXT | Type du texte : `loi`, `ordonnance`, `decret`, `arrete`, `circulaire`, etc. |
| `number` | TEXT | Numéro du texte, par exemple `90-11` |
| `title` | TEXT, nullable | Titre complet |
| `date_signed` | TEXT, nullable | Date de signature ISO |
| `jo_number` | TEXT, nullable | Numéro du Journal officiel |
| `jo_date` | TEXT, nullable | Date de publication ISO |
| `source_url` | TEXT, nullable | Source du document |
| `rank_level` | INTEGER, 1–5 | Rang juridique selon la liste ci-dessus |
| `language` | TEXT, défaut `fr` | Langue du texte |
| `pdf_path` | TEXT, nullable | Chemin local du PDF source |

## Table `articles`

Une ligne contient le texte d'un article et ses métadonnées de structure. La version de référence P2 a un identifiant textuel stable.

| Colonne | Type | Règle / sens |
|---|---|---|
| `article_id` | TEXT, clé primaire | Convention d'identifiant ci-dessus |
| `text_id` | TEXT, clé étrangère vers `texts.text_id` | Texte parent |
| `number` | TEXT | Numéro affiché, conservé comme texte |
| `sort_key` | INTEGER | Partie entière initiale du numéro |
| `suffix` | TEXT, nullable | Suffixe éventuel (`bis`, `ter`, etc.) |
| `parent_title` | TEXT, nullable | Titre parent |
| `parent_chapter` | TEXT, nullable | Chapitre parent |
| `parent_section` | TEXT, nullable | Section parente |
| `content` | TEXT | Contenu intégral de l'article |
| `paragraphs` | TEXT | Liste JSON des alinéas |
| `status` | TEXT, défaut `in_force` | `in_force` ou `repealed` |
| `valid_from` | TEXT, nullable | Début ISO de validité lorsqu'il est connu |
| `valid_to` | TEXT, nullable | Fin ISO de validité; NULL si non bornée |
| `source_url` | TEXT, nullable | Provenance de l'article |

La paire (`text_id`, `number`) est unique.

## Table `relations`

Une relation orientée va de `source_id` vers `target_id`. Chaque identifiant désigne un `text_id` ou un `article_id`.

| Colonne | Type | Règle / sens |
|---|---|---|
| `relation_id` | INTEGER, clé primaire | Généré automatiquement |
| `source_id` | TEXT | Identifiant source |
| `target_id` | TEXT | Identifiant cible |
| `type` | TEXT | `modifies`, `repeals`, `applies`, `adds` ou `cites` |

## Table `chunks`

Une ligne est une unité indexable. En règle générale, un article donne un chunk; un article long peut être découpé par paragraphes tout en gardant le même `article_id`.

| Colonne | Type | Règle / sens |
|---|---|---|
| `chunk_id` | TEXT, clé primaire | `article_id` ou `article_id#partie` |
| `article_id` | TEXT, clé étrangère vers `articles.article_id` | Article cité par le chunk |
| `part` | INTEGER | Numéro de partie, à partir de 1 |
| `n_parts` | INTEGER | Nombre total de parties |
| `text` | TEXT | Texte montré au lecteur et au système de réponse |
| `text_for_embedding` | TEXT | Contexte et texte utilisés par la recherche sémantique |
| `n_chars` | INTEGER | Longueur du texte |
| `source_url` | TEXT, nullable | Provenance |

Le constructeur met à jour la table SQLite et préserve les JSON d'équipe sous `data/interim/`.

## Table `versions`

`versions` porte les rédactions successives et leurs périodes de validité. L'identifiant d'article est lié au contrat P2; `content`, `valid_from` et `valid_to` décrivent la rédaction et sa période. Le schéma partagé définit les colonnes réellement chargées.

La colonne additionnelle `verification_status` est nullable et, lorsqu'elle est renseignée, accepte uniquement :

- `verifie_jo_officiel`
- `verifie_copie_publiee`
- `a_verifier`

Les lignes P3 déjà enregistrées ne doivent pas être réécrites pour appliquer cette liste. amendment_verification conserve le statut CSV original et actuel, le statut contractuel et la clé de chaque opération.

## Ordre de construction

1. `python -m src.structuring.build_db` lit `src/common/schema.sql` et charge les articles P2 dans `data/db/qanun.db`.
2. `python -m src.structuring.chunks` construit la table `chunks` sans remplacer les JSON d'équipe.
3. Exécuter le chargeur de versions P3 sur la même base.
4. Exécuter `python -m src.structuring.validate`.
5. Exécuter `python -m src.versions.validate_versions`.

La commande d'ensemble est `python -m src.common.build_all`. Elle sauvegarde d'abord toute base existante sous `data/db/qanun.db.bak`; elle n'écrase pas un fichier `.bak` déjà présent.

## Graphe de connaissances (semaine 3, P2)

**Décision du 27/11/2026 avec P3 (Mohcen) :** le graphe est stocké dans des fichiers séparés, `data/graph/nodes.csv` et `data/graph/edges.csv`, construits par `python -m src.graph.build_graph` à partir de `data/db/qanun.db` (tables `texts`, `articles`, `relations`, `versions`, `amendment_verification`) et de `data/interim/evolution_blocks.json`. La table `relations` n'est pas modifiée. Le résultat est identique à chaque exécution.

**Nœuds** (`nodes.csv` : node_id, entity, label, type, number, status, date_signed, jo_number, jo_date, valid_from, valid_to, repeal_date, repealing_text_id, modifying_text_id, verification_status, source_url, origin) : `Text` (`text:<text_id>`), `Article` (`article:<article_id>`), `Version` (`version:<version_id>`). Les colonnes `date_signed`, `jo_number` et `jo_date` concernent les nœuds Text ; les colonnes `valid_from`, `valid_to`, `repeal_date`, `repealing_text_id`, `modifying_text_id` et `verification_status` concernent les nœuds Version et conservent les dates juridiques réelles de la table `versions`.

**Arêtes** (`edges.csv` : source, target, relation, status, source_url, provision, origin) :

| Relation | Sens | Origine | Statut |
|---|---|---|---|
| `belongs_to` | Article → Text ; Version → Article | tables `articles` et `versions` | `structural` ou statut de la version |
| `modifies`, `repeals`, `adds` | Text → Article ; liens Text → Text conservés | table `relations` | statut de `amendment_verification` (le plus faible si plusieurs dispositions), ou `summary_link` pour Text → Text |
| `applies` | décret → Article | lignes « Textes d'application » de `evolution_blocks.json` | `verifie_index_jo` (4) / `verifie_copie_publiee` (7) / `rejete_revue` (10) après contrôle manuel P2 et recoupement, 2026-12-11 |
| `cites` | Article → Article | expression régulière sur le contenu des articles | `verifie_texte_loi` (20) après lecture manuelle P2, 2026-12-04 |

**Contrôles d'intégrité** (affichés à chaque exécution) : aucune arête ne pointe vers un nœud absent ; chaque arête `modifies`, `repeals` ou `adds` a une source et un statut ; décompte par type de nœud et d'arête.

**Résultat final au 02/12/2026 (après intégration des versions de P3) :** 263 nœuds (179 Article, 52 Version, 31 Text, 1 Concept) et 345 arêtes. `python -m src.graph.build_graph` redonne ces nombres ; le tableau ci-dessous est généré par `python -m src.graph.graph_table` (copie dans `docs/graph_table.md`).

| Relation | Statut de vérification | Nombre |
|---|---|---:|
| adds | verifie_jo_officiel | 21 |
| applies | rejete_revue | 10 |
| applies | verifie_copie_publiee | 7 |
| applies | verifie_index_jo | 4 |
| belongs_to | structural | 178 |
| belongs_to | verifie_jo_officiel | 32 |
| cites | verifie_texte_loi | 20 |
| mentions | lexical_match_unreviewed | 5 |
| modifies | summary_link | 10 |
| modifies | verifie_jo_officiel | 51 |
| repeals | verifie_jo_officiel | 7 |
| **Total** | | **345** |

**Chiffres actuels.** Le nombre de nœuds et d'arêtes et le tableau relation × statut ne sont plus recopiés dans ce contrat : ils sont dans [graph_summary.md](graph_summary.md), généré par `python -m src.graph.graph_table` à partir de `data/graph/nodes.csv` et `edges.csv`. Les anciennes valeurs (220/298, 225/300, 295) sont remplacées ; voir l'historique git.

**Limites connues :**
- 21 nœuds Article (par exemple 87 bis, 56 bis 1) n'existent pas dans les 158 articles de base : ils sont créés par des textes modificatifs, statut `created_by_amendment`.
- 20 décrets d'application sont ajoutés comme nœuds Text à partir des listes du portail (date et numéro du JO lus dans la source) ; l'URL du JO est dérivée du numéro. Les 21 arêtes `applies` ont été contrôlées (semaine 4, puis recoupement du 11/12) : 4 par l'index `jo-ref-index.json` (`verifie_index_jo`), 7 sur la copie du portail seulement (`verifie_copie_publiee`, décrets d'avant 2002), et 10 rejetées (`rejete_revue`) : ces décrets (fonds spéciaux, crédits bonifiés, échange d'informations fiscales, décret législatif 94-03) figurent dans le bloc d'évolution de l'art. 87 bis, sous l'art. 90 de la loi 14-10, et ne s'appliquent pas à l'art. 87 (SNMG). Les arêtes rejetées restent dans le CSV mais ne sont servies ni par `queries.py` ni par `chain.py`.
- `cites` : 20 arêtes, toutes relues en contexte à la main en semaine 4 (`verifie_texte_loi`). « articles 38 à 52 » (art. 145) n'enregistre que les deux extrémités. Les renvois vers une autre loi (par exemple « articles 1 à 179 … de la loi n° 78-12 » dans l'art. 157) sont écartés.

Historique de l'intégration P3 (semaine 3) : voir [P3_GRAPH_REVIEW.md](P3_GRAPH_REVIEW.md). Les chiffres à jour sont dans [graph_summary.md](graph_summary.md).

Semaine 4 et recoupement du 11/12/2026 : les 41 relations `cites` (20) et `applies` (21) ont été contrôlées à la main par P2 (`data/week4/graph_edge_review_week4.csv` : verdict, preuve, relecteur, date). Aucune relation ne reste en `regex_to_check` ni en `portal_listed_unverified`. Total inchangé : 263 nœuds, 345 relations. Un recoupement automatisé (Claude Sonnet 5.5, assistant d'IA, pas un membre de l'équipe) donne un accord de 31/41 (76 %) ; les 10 désaccords (tous des `applies`) ont été tranchés par Ikram. Les décrets d'avant 2002 retenus sont contrôlés sur la copie du portail, pas encore sur le scan du JO. La relecture par un second membre humain reste à faire.

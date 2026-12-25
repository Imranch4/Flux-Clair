# Étape 6 : les données

## 1. Lancer la base sur ton PC

1. Copie `.env.example`, renomme la copie en `.env`, et mets un mot de passe
   après `POSTGRES_PASSWORD=`.
2. Lance Docker Desktop, puis, dans le dossier du projet :

```
docker compose up -d
python src/telecharger_donnees.py
python src/construire_base.py
python -m pytest
```

La base n'est joignable que depuis ton PC (`127.0.0.1`), pas depuis le réseau.
Les données restent dans un volume Docker (`flux_clair_pgdata`) quand on arrête
la base avec `docker compose down`.

`construire_base.py` efface puis reconstruit les 3 couches en **une seule
transaction** : si une étape échoue, la base garde son état précédent au lieu
d'être à moitié construite. Durée mesurée : environ 9 secondes.

## 2. Du fichier aux tables

| Couche | Table | Lignes | Ce qui se passe |
|---|---|---|---|
| `brut` | `evenement` | 141 712 | Le CSV copié tel quel (commande `COPY`), tout en texte, avec le numéro de ligne du fichier |
| `propre` | `evenement` | 140 060 | Types corrigés, `?` remplacé par NULL, 5 lignes `-100` et 1 647 lignes hors période retirées |
| `etoile` | `fait_evenement` | 140 060 | 1 ligne = 1 mise à jour |
| `etoile` | `fait_sejour` | 115 416 | 1 ligne = le temps entre deux mises à jour, rangé dans une case équipe × état |
| `etoile` | `fait_incident` | 24 644 | 1 ligne = 1 incident |

Contrôle : 141 712 − 5 − 1 647 = 140 060 lignes, et 140 060 − 24 644 = 115 416
séjours, car la dernière ligne de chaque incident (`Closed`) n'a pas de suivante.

## 3. Les règles de nettoyage

| Règle | Pourquoi |
|---|---|
| `?` → NULL (valeur vide) | Dans ce fichier, `?` veut dire « inconnu » (étape 2) |
| Dates lues au format `JJ/MM/AAAA HH:MM`, sans fuseau | Le fuseau n'est pas connu : on ne décale rien. Un test vérifie qu'aucune date du fichier n'est perdue |
| 5 lignes à l'état `-100` retirées | Code inconnu, 2 incidents seulement |
| Incidents ouverts du 29/02 au 31/05/2016 seulement | 98,9 % du fichier. Après, il y a moins de 100 ouvertures par mois (274 incidents écartés) |
| Les 5 « doublons » de compteur **gardés** | Vérifiés un par un : même incident et même `sys_mod_count`, mais une autre heure, un autre état ou une autre équipe. Ce sont de vraies mises à jour |
| Ordre des événements : **heure**, puis compteur `sys_mod_count`, puis ligne du fichier | Trié par compteur seul, l'heure recule dans 5 incidents (justement ceux des « doublons »), ce qui ferait des durées négatives. Le compteur sert à départager les 14 118 événements à la même minute |
| Une ligne sans équipe garde l'équipe précédente | Choix de l'étape 3 : 11 809 lignes complétées. Avant toute équipe, l'incident est « sans équipe » (code 0) |
| Colonnes sur des personnes **retirées** dès la couche `propre` | `caller_id`, `opened_by`, `assigned_to`, `resolved_by`, `sys_created_by`, `sys_updated_by` : le projet n'analyse que des équipes. Ce qu'on ne garde pas ne peut pas servir à classer quelqu'un. Un test le vérifie |
| Colonnes presque vides retirées | `cmdb_ci`, `problem_id`, `rfc`, `vendor`, `caused_by` (98 à 100 % vides) et `sys_created_at` (37,5 % vide, et `opened_at` donne déjà l'heure d'ouverture) |

## 4. Le schéma en étoile

```mermaid
erDiagram
    fait_incident ||--o{ fait_evenement : "contient"
    fait_incident ||--o{ fait_sejour : "contient"
    dim_date ||--o{ fait_incident : "date d'ouverture"
    dim_date ||--o{ fait_evenement : "date"
    dim_date ||--o{ fait_sejour : "date de début"
    dim_priorite ||--o{ fait_incident : "priorité"
    dim_priorite ||--o{ fait_evenement : "priorité"
    dim_priorite ||--o{ fait_sejour : "priorité"
    dim_categorie ||--o{ fait_incident : "catégorie"
    dim_categorie ||--o{ fait_evenement : "catégorie"
    dim_canal ||--o{ fait_incident : "canal"
    dim_etat ||--o{ fait_evenement : "état"
    dim_etat ||--o{ fait_sejour : "étape (colonne du Makigami)"
    dim_equipe ||--o{ fait_evenement : "équipe"
    dim_equipe ||--o{ fait_sejour : "équipe (ligne du Makigami)"
```

**Les tables de faits :**

- `fait_incident` : ouverture, résolution, fermeture, **délai de résolution en
  heures** (temps écoulé), verdict SLA final (`sla_respecte`), priorité à
  l'ouverture et priorité finale, canal, nombre de mises à jour, nombre de
  mises à jour absentes du journal, et si le parcours commence bien par `New`.
  La colonne `code_cloture` est marquée **interdite pour l'alerte**, car elle
  n'est connue qu'à la fermeture.
- `fait_evenement` : chaque mise à jour, avec son rang dans l'incident, son
  état, son équipe (complétée), sa priorité et sa catégorie à ce moment-là.
- `fait_sejour` : la **brique du Makigami**. Le temps entre une mise à jour et
  la suivante est rangé dans l'état et l'équipe de la première. La colonne
  `duree_avant_resolution_h` coupe ce qui dépasse la résolution, pour ne pas
  compter les 5 jours de fermeture automatique.

**Les dimensions :** `dim_etat` (8 états, avec un libellé en français et une
famille : ouverture, traitement, attente, résolution, clôture), `dim_equipe`
(74 équipes + « sans équipe »), `dim_priorite`, `dim_categorie`, `dim_canal`, et
`dim_date` (une ligne par jour, avec la semaine, le mois et le week-end).

Les liens entre tables sont des **clés étrangères** : PostgreSQL refuse une
ligne de fait qui pointerait vers une équipe ou une date inexistante.

## 5. Les tests automatiques (19 à cette étape)

Fichier [`tests/test_qualite_donnees.py`](../tests/test_qualite_donnees.py),
lancé par `python -m pytest`, en local et sur GitHub Actions à chaque envoi.

| Famille | Ce qui est vérifié |
|---|---|
| Complétude | 141 712 lignes et 36 colonnes dans `brut` ; 24 644 incidents et 140 060 événements dans la période |
| Nettoyage | plus aucun `?`, plus d'état `-100`, aucune date du fichier perdue à la conversion, dates dans l'ordre |
| Vie privée | aucune colonne sur des personnes dans `propre` et `etoile` |
| Sens de `made_sla` | dans chaque priorité, le délai médian des `false` est plus de 10 fois celui des `true` ; la bascule à `false` est sur la ligne `Closed` dans plus de 99,9 % des cas ; 9 020 incidents hors SLA |
| Étoile | 1 ligne par incident, tous finissent `Closed`, 1 séjour par événement sauf le dernier, aucune durée négative |
| Cohérence | pour chaque incident, la **somme des séjours** égale le délai de résolution, à moins d'une minute près ; l'équipe complétée est identique à celle du fichier quand elle y est écrite |

**Un test doit savoir échouer.** On l'a vérifié en cassant exprès la base :
avec le sens de `made_sla` inversé et une durée mise à −1, 3 tests ont échoué.
Après reconstruction, les 19 tests repassent.

## 6. Chiffres de la période retenue

| | |
|---|---|
| Incidents | 24 644 |
| Respect du SLA | **63,4 %** (9 020 incidents hors SLA) |
| Incidents sans `resolved_at` | 1 546 (dont 1 543 avec une date reprise de la dernière ligne « Résolu », règle ajoutée à l'[étape 7](07_makigami.md)) |
| Incidents avec des mises à jour absentes | 9 135 |
| Incidents qui ne commencent pas par `New` | 8 465 |
| Délai médian, priorité 3 | 0,70 h si SLA respecté, 199,95 h si SLA dépassé (avec la règle de l'étape 7) |
| Taille de la base | 144 Mo |

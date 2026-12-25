# Étape 8 : l'alerte précoce

**Question :** 1 heure après l'ouverture d'un ticket, peut-on dire s'il va
dépasser son SLA, et pourquoi ?

**Réponse courte :** oui, mieux qu'une règle simple, et c'est prouvé. Mais
l'alerte reste imparfaite. Parmi les tickets qu'elle signale, **2 sur 3**
dépassent vraiment le SLA, contre 4 sur 10 si l'on choisissait au hasard.

Code : [`sql/04_alerte.sql`](../sql/04_alerte.sql) (les informations à T),
[`src/alerte.py`](../src/alerte.py) (le modèle). Résultats complets :
[`resultats/08_alerte.json`](resultats/08_alerte.json). Pour relancer :

```
python src/construire_base.py
python src/alerte.py
```

## 1. Ce que le modèle a le droit de savoir

**L'instant T = ouverture + 1 heure.** On ne prend que les tickets **encore
ouverts** à T : 15 645 tickets. Ils couvrent **1 667 des 1 688 dépassements de
mai** : les 21 autres étaient déjà résolus avant T, et l'alerte ne pouvait plus
rien pour eux.

Chaque information vient d'une mise à jour faite **avant ou à T** :
- **la photo du ticket** à sa dernière mise à jour connue : étape, priorité,
  impact, urgence, catégorie, sous-catégorie, symptôme, lieu, canal, équipe ;
- **ce qui s'est passé** depuis l'ouverture : nombre de mises à jour, d'équipes
  et de réaffectations, passage en attente de l'utilisateur, priorité modifiée ;
- **le contexte** : heure et jour d'ouverture, minutes sans mise à jour, et
  **charge du service**, c'est-à-dire le nombre de tickets ouverts et pas encore
  résolus dans tout le service à T.

**Les colonnes interdites.** On a cherché les colonnes du journal qui ne
changent **jamais** pendant la vie d'un ticket :

| Colonne | Incidents où elle change | Décision |
|---|---:|---|
| `closed_code`, `resolved_at`, `closed_at` | 0 % | **interdites** : ce sont des valeurs **finales** recopiées sur toutes les lignes, même sur la ligne « Nouveau » |
| `knowledge` (une fiche de connaissance a servi à résoudre) | 0,84 % | **écartée** : elle change très peu et son sens parle de la résolution, donc dans le doute on ne la prend pas |
| `made_sla` | écrit à la fermeture (étape 2) | **jamais une information**, seulement la **cible** |
| `u_priority_confirmation` | 76,5 % | gardée : c'est une vraie photo à l'instant de la mise à jour |

Les **tests automatiques** ([`tests/test_alerte.py`](../tests/test_alerte.py))
vérifient :
- **aucune colonne interdite** n'entre dans le modèle ;
- **aucune mise à jour postérieure à T** n'est utilisée ;
- **tous les tickets sont encore ouverts** à T ;
- **le nombre de mises à jour** recalculé à part donne le même résultat ;
- **la charge du service** ne compte que le passé.

## 2. Le protocole, fixé à l'étape 3 avant les résultats

| | |
|---|---|
| Apprentissage | incidents ouverts du 29/02 au 30/04/2016 : 11 540 tickets, 58,6 % de dépassements |
| Test | incidents ouverts en **mai 2016**, jamais vus par le modèle : 4 105 tickets, 40,6 % de dépassements |
| Choix du modèle | entre deux candidats, une **régression logistique** et des **arbres boostés** (*HistGradientBoosting*), sur une validation prise **dans** l'apprentissage (16-30 avril), jamais sur mai |
| Règle à battre | 1 point par condition vraie à T : priorité 1 ou 2 ; au moins 2 équipes ; en attente de l'utilisateur. Score de 0 à 3 |
| Verdict | « meilleur » seulement si l'intervalle à 95 % (bootstrap, 1 000 tirages) de l'écart de précision moyenne est entièrement au-dessus de zéro |

**La validation interne** a choisi les **arbres boostés** : précision moyenne de
0,667, contre 0,653 pour la régression logistique et 0,490 pour la règle.

## 3. Les résultats sur mai (testé une seule fois)

| | Précision moyenne | Rappel à 20 % | Précision à 20 % | AUC ROC |
|---|---:|---:|---:|---:|
| **Modèle** (arbres boostés) | **0,633** | **33,0 %** | **67,0 %** | 0,695 |
| Règle simple | 0,426 | 21,7 % | 44,0 % | 0,516 |
| Hasard | 0,406 | 20,0 % | 40,6 % | 0,500 |

**Comment lire ce tableau :**
- **Rappel à 20 %.** Si l'équipe regarde chaque jour les 20 % de tickets les
  plus risqués (821 tickets en mai), elle y trouve 33,0 % des futurs
  dépassements, soit 550 sur 1 667.
- **Précision à 20 %.** Parmi ces 821 tickets signalés, 67,0 % dépassent
  vraiment le SLA.
- **AUC ROC.** Si l'on tire un ticket qui va dépasser et un qui ne va pas
  dépasser, le modèle met le premier plus haut dans 69,5 % des cas.

**Écart modèle − règle, intervalle à 95 % :** de **+0,188 à +0,229** sur la
précision moyenne, et de **+9,7 à +13,2 points** sur le rappel à 20 %.

**Verdict : le modèle fait mieux que la règle simple, et c'est prouvé.** La
règle simple, elle, fait à peine mieux que le hasard (AUC 0,516).

**Les limites à dire honnêtement :**
- **Une AUC de 0,695, c'est modeste.** Le modèle trie mieux que le hasard, mais
  il se trompe souvent. Un ticket signalé sur 3 ne dépassera pas le SLA.
- **Un seul mois de test.** Mai a peut-être été un mois particulier.
- **Le modèle ne connaît pas le délai promis** de chaque priorité (étape 2).

## 4. Une rupture dans les données : mars 2016

En préparant le modèle, on a vu que le taux de dépassement change beaucoup au
cours de la période :

| Mois d'ouverture | Incidents | Hors SLA | Délai médian |
|---|---:|---:|---:|
| Mars 2016 | 8 995 | 60,1 % | 49,4 h |
| Avril 2016 | 7 934 | 23,3 % | 2,7 h |
| Mai 2016 | 7 508 | 22,5 % | 2,0 h |

La semaine du 7 mars atteint **95,8 %** de dépassements. **Les données ne disent
pas pourquoi** : une vague d'incidents, le démarrage de l'outil, un changement
de règle de SLA ? C'est une question à poser au métier.

**Ce qu'on en fait :**
- **Le protocole n'est pas changé après coup.** Le résultat officiel est celui
  du tableau de la partie 3.
- **Une analyse à part, ajoutée après avoir vu cette rupture**, apprend
  seulement sur avril. Elle donne une précision moyenne de 0,610 sur mai,
  **plus basse** que le protocole (0,633). Garder mars dans l'apprentissage n'a
  donc pas nui au modèle.
- **C'est important pour l'étape 9.** Régler le jumeau sur mars-avril puis le
  vérifier sur mai serait le comparer à une autre situation. Ce choix sera
  discuté à l'étape 9.
- **C'est aussi important pour la direction.** Le taux global de 63,4 % de SLA
  respecté (I1) mélange un mois de mars très mauvais et deux mois stables,
  autour de 77 %. La page « Direction » de Power BI devra montrer la
  **tendance**, pas seulement le total.

## 5. Les raisons de chaque alerte

Pour chaque ticket, on donne les **3 informations qui font le plus monter son
risque**. Méthode, simple à expliquer : on remplace une information par sa
valeur la plus courante et on regarde de combien le risque baisse. Exemple réel
de mai :

| Risque | Raisons | A vraiment dépassé ? |
|---:|---|---|
| 87 % | équipe : Équipe 65 (+21 pts) ; déjà en attente utilisateur : oui (+17 pts) ; sous-catégorie : Sous-catégorie 170 (+13 pts) | non |
| 68 % | charge du service : 1 278 (+16 pts) ; équipe : Équipe 57 (+12 pts) ; minutes sans mise à jour : 56 (+3 pts) | oui |

Parmi les 821 tickets signalés, la 1ʳᵉ raison est le plus souvent l'**équipe**
(278 fois), la **priorité** (175), la **sous-catégorie** (163) ou la **charge du
service** (115).

**Prudence :**
- **« Équipe » n'est pas un reproche.** Cela veut dire que les tickets qui
  arrivent chez cette équipe dépassent souvent le SLA, peut-être parce qu'elle
  reçoit les cas difficiles.
- **La méthode est approchée.** Elle teste une information à la fois et ignore
  les effets combinés. 2 tickets signalés n'ont aucune raison qui dépasse
  1 point.

Les 4 105 tickets de mai, avec leur risque, leur rang et leurs raisons, sont
dans la table `alerte.score`, que Power BI lira à l'étape 10.

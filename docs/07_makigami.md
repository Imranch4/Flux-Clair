# Étape 7 : la carte Makigami en SQL

Toute la carte est calculée en SQL dans [`sql/03_makigami.sql`](../sql/03_makigami.sql),
et reconstruite par `python src/construire_base.py`. Les tableaux complets sont
dans [`resultats/07_makigami.md`](resultats/07_makigami.md) (généré par
`python src/exporter_makigami.py`).

Rappel : tous les temps sont des **temps écoulés** (heures de calendrier) entre
deux mises à jour du journal, **jamais du temps travaillé**.

## 1. Comment la carte est construite

| Élément du Makigami | Dans les données |
|---|---|
| **Lignes** | les équipes. On montre les 10 qui cumulent le plus de temps écoulé, plus « Autres équipes » (64 équipes) et « Sans équipe » (avant la première affectation) : **12 lignes** |
| **Colonnes** | les étapes, c'est-à-dire les états du ticket : Nouveau, En cours, 4 types d'attente, Résolu |
| **Case** | le temps passé par les tickets dans cette étape, chez cette équipe : part du temps total, durée médiane, 90ᵉ centile, nombre d'incidents. Une case avec moins de 30 incidents est marquée `*`, car son chiffre est fragile |
| **Flèches** | les mouvements entre cases, classés en 5 types : changement d'étape, passage à une autre équipe, retour vers une équipe déjà vue, première affectation, réouverture |

**Le passage, brique de base.** Un ticket qui reste « En cours » dans la même
équipe pendant 3 mises à jour forme **un seul passage** dans la case, et non 3
petits séjours. Sans cette fusion, la durée médiane serait faussement courte.
Un test vérifie que la fusion ne perd ni ne crée une seule minute de temps.

**Seul le temps avant la résolution compte.** La fermeture automatique
(environ 5 jours après la résolution) n'est pas une perte que l'équipe peut
réduire. Un test vérifie qu'aucune case ne contient de temps après la résolution.

## 2. Deux corrections trouvées en construisant la carte

**1. La date de résolution manquante.** Une première version de la carte mettait
7,1 % du temps total dans la colonne « Résolu ». En cherchant pourquoi, on a
trouvé deux choses :

- `resolved_at` est **toujours** l'heure de la dernière ligne « Resolved » du
  journal, pour 100 % des incidents qui ont les deux. Un test le prouve ;
- 1 543 des 1 546 incidents sans `resolved_at` ont pourtant une ligne
  « Resolved ». Pour eux, on comptait par erreur la fermeture automatique.

**La règle :** quand `resolved_at` manque, on reprend l'heure de la dernière
ligne « Resolved ». Ce n'est pas inventer une valeur : c'est la même
information, présente ailleurs dans le journal. Seuls 3 incidents, fermés
sans aucune résolution, sont exclus.

**Effet :** le délai médian passe de 21,98 h à **15,75 h**. Les incidents qu'on
excluait étaient surtout des tickets rapides, dont 1 361 sur 1 546 ont respecté
le SLA. Les exclure gonflait donc le délai. La colonne « Résolu » tombe à 1,3 %
du temps.

**Sensibilité :** 548 incidents ont été résolus une première fois, puis repris.
Si l'on mesurait jusqu'à la **première** résolution, le délai médian serait
d'environ 21,0 h au lieu de 22,0 h, sur le périmètre des incidents qui ont un
`resolved_at`. On garde le champ officiel de ServiceNow.

**2. L'ordre des événements compte.** Si l'on donne à PM4Py les lignes dans un
ordre mélangé, environ **6 759 passages sur 115 416 (5,9 %)** changent, car le
journal n'est précis qu'à la minute. La règle d'ordre de l'étape 6 (heure, puis
compteur, puis ligne du fichier) n'est donc pas un détail : elle est écrite et
testée.

## 3. Ce que montre la carte

**Où le temps s'écoule** (part du temps écoulé avant résolution, toutes équipes) :

| Étape | Part du temps |
|---|---:|
| Nouveau | 25,9 % |
| En cours | 34,1 % |
| Attente utilisateur | 29,6 % |
| Attente fournisseur | 6,5 % |
| Attente problème | 2,3 % |
| Attente preuve | 0,2 % |
| Résolu (avant une reprise) | 1,3 % |
| Fermé | 0,1 % |

**38,6 %** du temps écoulé avant résolution est passé **en attente** (I8), dont
29,6 points en attente de l'utilisateur. Cela soutient le choix de l'action C
(check-list à l'ouverture), sans prouver qu'elle marcherait.

**Les équipes** (observations, pas des jugements) :

- **L'équipe 70** touche 15 099 incidents sur 24 644, avec des passages très
  courts : médiane de 0,4 h en « Nouveau » et de 0,6 h en « En cours ».
  C'est probablement le centre de services (premier niveau), mais **c'est une
  hypothèse** : les noms des équipes sont codés.
- **L'équipe 9** ne voit que 440 incidents, mais elle cumule **16,2 %** de tout
  le temps écoulé. Ses passages médians durent 768,6 h « En cours » et
  1 384,8 h « En attente fournisseur ». 90,5 % des incidents passés par elle ont
  dépassé le SLA.
  Prudence : cette équipe reçoit peut-être les cas les plus difficiles. C'est
  exactement la question à poser lors d'un **Gemba**, sur place avec l'équipe,
  avant toute conclusion.

**Le ping-pong** (indicateurs I4 à I6) :

| Indicateur | Valeur |
|---|---:|
| Passages entre équipes par incident (moyenne) | 0,765 |
| Incidents avec 2 passages entre équipes ou plus | 17,07 % |
| Incidents qui reviennent vers une équipe déjà vue | 10,53 % |
| Incidents avec un retour en arrière (équipe déjà vue ou réouverture) | 11,26 % |
| Incidents traités par une seule équipe | 61,09 % |

Le journal montre **18 856** passages entre équipes. Le compteur de ServiceNow,
`reassignment_count`, en totalise 23 183. L'écart est normal : ce compteur
inclut aussi les changements de **personne** au sein d'une équipe, et il manque
des mises à jour dans le journal pour 37 % des incidents (étape 2).

## 4. Le contrôle avec PM4Py

[`src/controle_pm4py.py`](../src/controle_pm4py.py) donne à PM4Py seulement les
événements (incident, étape ou équipe, heure), et PM4Py recompte lui-même les
passages (son *directly-follows graph*). Résultat dans
[`resultats/07_controle_pm4py.json`](resultats/07_controle_pm4py.json) :

| Contrôle | Paires identiques | Passages PM4Py | Passages SQL |
|---|---:|---:|---:|
| Étape → étape suivante | **43 / 43** | 115 416 | 115 416 |
| Équipe → autre équipe (ping-pong) | **1 045 / 1 045** | 18 856 | 18 856 |

**Cible de l'étape 1 atteinte : 100 % identiques.** Ce contrôle tourne aussi
dans les tests automatiques, à chaque envoi sur GitHub.

Attention : PM4Py est sous licence **AGPL v3**. On l'utilise seulement comme
outil de contrôle. On en tiendra compte au moment de choisir la licence du
dépôt (étape 11).

## 5. Les tests (8 de plus, 28 au total)

[`tests/test_makigami.py`](../tests/test_makigami.py) vérifie :
- **les valeurs de référence** des 12 indicateurs, que Power BI devra retrouver à l'étape 11 ;
- **que les cases contiennent exactement tout le temps des séjours**, et que leurs parts font 100 % ;
- **que deux passages qui se suivent ne sont jamais dans la même case** ;
- **la cohérence du ping-pong** : un incident traité par une seule équipe n'a ni passage ni retour ;
- **que les flèches de retour sont égales à la somme des retours par incident** ;
- **qu'aucune case ne contient de temps après la résolution** ;
- **le contrôle PM4Py à 100 %.**

Le fichier des tests de qualité a gagné un test : celui qui prouve que
`resolved_at` est toujours la dernière ligne « Resolved ».

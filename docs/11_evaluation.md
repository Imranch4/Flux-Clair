# Étape 11 : l'évaluation, sans arrondir dans le sens qui arrange

**But :** vérifier que le rapport dit vrai, mesurer l'écart entre le jumeau et la réalité,
et faire le bilan des objectifs fixés à l'étape 1, **avant** d'avoir vu les résultats.

## 1. Les 15 chiffres de Power BI comparés au SQL

15 mesures du rapport, prises sur les 4 pages, chacune dans un filtre différent (un mois,
une priorité, une case de la carte, une action choisie dans la liste...). Chaque chiffre est
recalculé en SQL directement sur les tables de la base, avec la même définition.

- Script : [`outils/verifier_powerbi.py`](../outils/verifier_powerbi.py)
- Requête DAX à coller dans Power BI : [`outils/verification_powerbi.dax`](../outils/verification_powerbi.dax)
- Résultats : [`resultats/11_verification_15_chiffres.json`](resultats/11_verification_15_chiffres.json)

| # | Page | Mesure | Filtre | SQL = Power BI |
|---|---|---|---|---|
| C01 | Direction | Incidents | aucun | 24 644 ✅ |
| C02 | Direction | Taux de respect du SLA | mars 2016 | 39,86 % ✅ |
| C03 | Direction | Délai médian (h) | avril 2016 | 2,70 h ✅ |
| C04 | Direction | Délai 90ᵉ centile (h) | priorité 4 | 447,86 h ✅ |
| C05 | Direction | Incidents hors SLA | priorité 2 | 402 ✅ |
| C06 | Direction | Incidents par semaine complète | aucun | 1 844 ✅ |
| C07 | Makigami | Part du temps | case Équipe 70 × En cours | 2,78 % ✅ |
| C08 | Makigami | Temps médian par passage | case Équipe 9 × Attente fournisseur | 1 384,78 h ✅ |
| C09 | Makigami | Part avec retour vers une équipe déjà vue | priorité 3 | 10,46 % ✅ |
| C10 | Makigami | Part du temps en attente | mai 2016 | 33,27 % ✅ |
| C11 | Tickets à risque | Précision des alertes | priorité 3 | 59,45 % ✅ |
| C12 | Tickets à risque | Dépassements trouvés | aucun | 32,99 % ✅ |
| C13 | Tickets à risque | Tickets signalés | priorité 4 | 2 ✅ |
| C14 | Simulateur | SLA simulé | C à 50 %, forte dépendance à la charge | 82,07 % ✅ |
| C15 | Simulateur | Heures gagnées par case | A à 75 %, case Autres équipes × En cours | 12 766,83 h ✅ |

**Résultat : 15 sur 15 identiques** (à un millionième près, l'écart d'arrondi entre deux
logiciels). Un test automatique ([`tests/test_verification.py`](../tests/test_verification.py))
vérifie que le SQL donne toujours ces chiffres quand la base est reconstruite.

**Un défaut que ce contrôle n'avait pas vu au début.** Dans la 1ʳᵉ version, C14 et C15
filtraient le scénario par son **code** (« A75 »). Le contrôle donnait 15 sur 15. Mais sur la
capture de la page Simulateur, le tableau « Heures gagnées par case » était faux : la liste
de la page filtre le scénario par son **libellé**, et la mesure perdait alors la référence
(−124 581 h au lieu de +12 767 h). La mesure a été corrigée (`REMOVEFILTERS('Scénarios')`),
et C14 et C15 filtrent maintenant comme la page. **Leçon : un contrôle doit utiliser le même
filtre que l'utilisateur, et il ne remplace pas une relecture des pages.**

## 2. Les 23 tickets vérifiés à la main

[`outils/preparer_20_tickets.py`](../outils/preparer_20_tickets.py) choisit les tickets
(graine fixe) et écrit une fiche. Pour chaque ticket, la fiche montre les lignes **brutes**
du fichier d'origine, lues directement dans le CSV, à côté de 5 points calculés par le
programme : date d'ouverture, date de résolution, priorité finale, SLA respecté, équipes
dans l'ordre. La fiche reste hors du dépôt, parce qu'elle contient des lignes du journal.

- **Les tickets :** 14 tirés au hasard, plus 6 cas difficiles (2 résolutions déduites,
  2 retours vers une équipe déjà vue, 2 réouvertures).
- **Une première relecture** de ces 20 tickets a été faite par une IA. Elle n'est pas
  comptée. Elle a montré que les 20 tickets finissaient tous en priorité 3 (94 % des
  incidents). **3 tickets ont été ajoutés** (priorités finales 1, 2 et 4) avant la
  vérification à la main.
- **Résultat de la vérification à la main par l'auteur : 23 tickets sur 23 justes,
  sur les 5 points.** Détail : [`resultats/11_tickets_verifies.json`](resultats/11_tickets_verifies.json).

Limite : 23 tickets montrent que les règles marchent sur des cas variés. Ils ne prouvent
pas qu'il n'y a aucune erreur sur 24 644 incidents. Les tests automatiques (étapes 6 à 9)
couvrent le reste.

## 3. Le jumeau face à la réalité de mai (I10)

La cible de l'étape 1 : **le délai médian et le taux de SLA réels de mai tombent dans la
fourchette simulée, avec un écart de 15 % au plus sur le délai médian.**

| Mai 2016 | Réel | Simulé, réglage avril (5ᵉ à 95ᵉ centile) | Écart | Dans la fourchette ? |
|---|---:|---|---:|---|
| Délai médian | 2,025 h | 2,292 h [2,016 ; 2,703] | +13,2 % | **oui, de justesse** : le réel dépasse le bas de la fourchette de 0,009 h (moins d'une minute) |
| Taux de respect du SLA | 77,52 % | 78,32 % [77,75 ; 79,05] | +0,8 point | **non** : le réel est 0,24 point sous la fourchette |
| Délai 90ᵉ centile | 291,1 h | 258,7 h [237,0 ; 272,2] | −11,2 % | **non** : le jumeau sous-estime les tickets longs |

**Le verdict : cible atteinte en partie seulement.**
- ✅ L'écart sur le délai médian (13,2 %) respecte la limite de 15 %.
- ❌ Le taux de SLA réel n'est pas dans la fourchette. La fourchette est étroite, parce
  qu'elle ne mesure que le hasard des tirages.
- ❌ **Le protocole écrit avant les résultats (réglage sur mars-avril) échoue nettement** :
  22,05 h simulées pour 2,03 h réelles, soit +989 %. Le réglage sur avril est une **variante
  ajoutée après avoir vu la rupture de mars 2016** (étape 8). Elle a été annoncée et choisie
  par une règle fixée avant ses résultats (le plus petit écart sur le délai médian), mais
  ce n'est pas le protocole d'origine.

Ce que cela change pour la décision : les gains simulés sont à lire comme un **ordre de
grandeur** et un **classement** (B pèse peu ; A et C dépendent de leur efficacité réelle),
pas comme des valeurs exactes. Les gains sur les tickets longs sont les moins sûrs.

## 4. La publication sur le web

Le compte étudiant de l'auteur a une licence Power BI **gratuite** (« Free »). Selon
Microsoft, la publication sur le web demande une licence Pro ou PPU. **Le rapport n'est
donc pas publié en ligne.** À la place :
- 4 captures des pages, tirées d'un export PDF de Power BI Desktop
  ([`captures/`](captures/)) ;
- une vidéo de démonstration de 90 secondes, sans son
  ([`captures/demo_90s.mp4`](captures/demo_90s.mp4)) : Direction, Makigami, Tickets à
  risque, puis le Simulateur avec la référence, puis A, C et B à 75 %. Elle a été
  enregistrée par un petit script qui clique dans Power BI Desktop et capture l'écran
  (environ 5 images par seconde).

## 5. Le bilan des objectifs de l'étape 1

| Brique | Cible (fixée à l'étape 1) | Résultat | Atteinte ? |
|---|---|---|---|
| Carte Makigami | 100 % des passages SQL identiques à PM4Py | 43/43 passages entre étapes, 1 045/1 045 passages entre équipes | ✅ |
| Alerte précoce | mieux qu'une règle simple, sur une période jamais vue | précision moyenne 0,633 contre 0,426 ; écart [+0,188 ; +0,229] à 95 % | ✅ |
| Jumeau numérique | réel dans la fourchette, écart ≤ 15 % sur le délai médian | délai médian oui (13,2 %) ; SLA et 90ᵉ centile non ; protocole d'origine échoué | ⚠️ en partie |
| Aide à la décision | gain en fourchette pour chacune des 3 actions, puis un classement | 9 scénarios en fourchette ; B en dernier ; A et C selon leur efficacité réelle | ✅ (classement partiel) |
| Fiabilité du rapport | 15/15 chiffres Power BI = SQL, 20 tickets vérifiés à la main | 15/15 (après une correction), 23/23 tickets | ✅ |
| Démo | changer d'action et voir carte, SLA et délai changer, en 90 s | vidéo de 90 s | ✅ |

## 6. Toutes les limites, au même endroit

- **Données :** un seul service, anonyme, de février à mai 2016. 37 % des incidents ont des
  mises à jour absentes. Les noms d'équipes sont codés.
- **Temps écoulé, pas temps travaillé :** le journal donne l'heure des mises à jour.
- **Mars 2016 reste inexpliqué** (60 % hors SLA, contre 23 % en avril et en mai).
- **Alerte :** AUC 0,695, c'est modeste ; un ticket signalé sur 3 ne dépassera pas ; un seul
  mois de test ; le modèle ne connaît pas le délai promis par priorité.
- **Jumeau :** horaires et taille des équipes inconnus (hypothèses) ; actions modélisées de
  façon optimiste ; un lien n'est pas une cause ; la fourchette ne mesure pas l'erreur des
  hypothèses ; réglé sur un seul mois.
- **Rapport :** pas de publication web (licence gratuite) ; les grands nombres des cartes
  s'affichent en milliers (« 25K ») ; le format PBIR est en préversion dans Power BI Desktop.
- **Vérifications :** 23 tickets à la main, pas tous ; les 15 chiffres ne couvrent pas
  toutes les mesures.

## 7. La licence du dépôt

Le code de ce dépôt est sous **licence MIT** ([`LICENSE`](../LICENSE)). PM4Py, utilisé
seulement par le script de contrôle [`src/controle_pm4py.py`](../src/controle_pm4py.py), garde
sa propre licence **AGPL v3** ; il n'est pas copié dans le dépôt. Les données (UCI, CC BY 4.0)
ne sont pas copiées non plus : le script les télécharge.

# Étape 3 : le cahier des charges

Les chiffres de cadrage de cette page viennent de [`src/cadrage.py`](../src/cadrage.py)
(résultats dans [`resultats/03_cadrage.json`](resultats/03_cadrage.json)). Ce sont
des **liens statistiques, pas des causes**. Ils servent à choisir quoi tester,
pas à prouver l'effet d'une action.

Périmètre des données : incidents ouverts du **29/02 au 31/05/2016**, soit
**24 644 incidents**, dont **36,6 %** hors SLA (voir l'[étape 2](02_faisabilite.md)).

## 1. Ce que fait la version 1

| # | Fonction | Résultat attendu |
|---|---|---|
| F1 | **Charger et nettoyer** le journal dans PostgreSQL, en schéma en étoile, avec des tests de qualité automatiques | une base rechargeable en une commande ; les tests tournent sur GitHub Actions |
| F2 | **Carte Makigami calculée en SQL** : équipes en lignes, étapes (états du ticket) en colonnes, temps écoulé dans chaque case, retours en arrière, indice ping-pong | des vues SQL lues par Power BI ; les passages comptés sont vérifiés avec PM4Py |
| F3 | **Alerte précoce** : pour chaque ticket encore ouvert **1 heure après son ouverture**, le risque de dépasser le SLA et les 3 raisons principales | un score de 0 à 100 % par ticket, comparé à une règle simple |
| F4 | **Jumeau numérique** (SimPy) réglé sur mars-avril 2016 et vérifié sur mai 2016 | l'écart entre la simulation et la réalité, sous forme de fourchette |
| F5 | **Test de 3 actions Lean** dans le jumeau, chacune avec 3 niveaux d'efficacité supposés | un gain estimé en fourchette, sur le délai et sur le SLA |
| F6 | **Rapport Power BI** de 4 pages : direction, Makigami, tickets à risque, simulateur | le choix d'une action change la carte, le SLA et le délai |
| F7 | **Supports de décision** : une fiche A3, 5 diapositives en anglais, un README en français et en anglais | des documents prêts pour un comité |

### Les 3 actions Lean testées

| Action | Idée Lean | Ce qu'on change dans le jumeau | Pourquoi elle |
|---|---|---|---|
| **A. Bonne équipe dès l'ouverture** | « bon du premier coup » | une part des tickets qui passent par plusieurs équipes va directement à l'équipe qui l'a résolu | seuls **61,1 %** des incidents restent dans une seule équipe ; le taux de dépassement passe de **25,8 %** (1 équipe) à **75,1 %** (4 passages ou plus) |
| **B. Fin du ping-pong** | supprimer les allers-retours | une part des retours vers une équipe déjà visitée (A → B → A) est supprimée | **10,5 %** des incidents (2 596) reviennent dans une équipe déjà visitée |
| **C. Check-list à l'ouverture** (3ᵉ action, choisie ici) | « qualité à la source » : recueillir tout de suite les informations de l'utilisateur | une part des passages en `Awaiting User Info` est supprimée | **22,0 %** des incidents passent par cet état, et **70,9 %** d'entre eux dépassent le SLA, contre **27,0 %** pour les autres |

Pour chaque action, l'efficacité est une **hypothèse** : on la teste à
**25 %, 50 % et 75 %**, parce qu'on ne sait pas combien de tickets l'action
corrigerait vraiment. Le résultat est donc toujours une fourchette.

Attention : un ticket qui attend l'utilisateur est peut-être *déjà* un ticket
difficile. Le lien de 70,9 % ne prouve pas qu'une check-list ferait gagner du
temps. C'est justement ce que le jumeau sert à estimer, avec ses hypothèses
écrites.

### Pourquoi l'alerte à « 1 heure après l'ouverture »

| Instant du calcul | Tickets encore non résolus | Taux de dépassement parmi eux | Part des dépassements encore évitables |
|---|---|---|---|
| ouverture | 99,8 % | 36,7 % | 100 % |
| **+ 1 h** | **69,7 %** | **50,1 %** | **95,4 %** |
| + 24 h | 51,5 % | 62,6 % | 88,1 % |
| + 72 h | 39,4 % | 75,2 % | 81,0 % |

*Ces chiffres ont été calculés avant la correction de la date de résolution
(étape 7). Après correction, 15 645 tickets (63,5 %) sont encore ouverts à
+ 1 h. Le choix de + 1 h ne change pas : voir l'[étape 8](08_alerte.md).*

À **+ 1 h**, le ticket a déjà été trié (priorité, catégorie, première équipe), et
**95,4 %** des futurs dépassements sont encore ouverts : on peut encore agir. Plus
tard, l'alerte devient plus facile, mais elle arrive trop tard.

### Comment on jugera l'alerte (fixé avant d'entraîner le modèle)

- **Découpage dans le temps :** le modèle apprend sur les incidents ouverts du
  29/02 au 30/04/2016 et il est testé sur ceux ouverts en **mai 2016**, qu'il n'a
  jamais vus.
- **Ce que le modèle a le droit de voir :** seulement ce qui est connu à
  l'ouverture + 1 h. Jamais `made_sla` avant la fermeture, `resolved_at`,
  `closed_at`, `closed_code`, `resolved_by`, ni les compteurs finaux.
- **La règle simple à battre :** un point par condition vraie à + 1 h :
  priorité 1 ou 2 ; déjà passé par 2 équipes ou plus ; en attente de
  l'utilisateur. Le score va donc de 0 à 3.
- **La mesure principale :** la **précision moyenne** (*average precision*,
  l'aire sous la courbe précision-rappel). Elle montre si les tickets
  vraiment à risque sont en haut de la liste.
- **La mesure concrète :** le **rappel à 20 %**. Si l'équipe regarde seulement
  les 20 % de tickets jugés les plus risqués, quelle part des futurs
  dépassements trouve-t-elle ?
- **Le verdict :** le modèle est « meilleur » seulement si sa précision moyenne
  dépasse celle de la règle, avec un intervalle de confiance à 95 % de l'écart
  (bootstrap) entièrement au-dessus de zéro. Sinon, on écrit qu'il ne fait pas
  mieux, et on garde la règle.

## 2. Ce que la version 1 ne fait pas

- **Aucune connexion à un vrai ServiceNow** et aucun temps réel. On rejoue un
  historique de 2016.
- **Aucun recalcul du SLA.** Le délai promis par priorité n'est pas dans les
  données : on utilise le verdict de ServiceNow (`made_sla` final).
- **Aucune mesure du temps travaillé.** Seulement le temps écoulé, en heures de
  calendrier, 24 h sur 24.
- **Aucune analyse ni aucun classement de personnes.** Le niveau le plus fin est
  l'équipe.
- **Aucune preuve de cause.** Le jumeau donne une estimation sous hypothèses, pas
  une promesse.
- **Aucune lecture du texte des tickets** : il a été retiré des données.
- **Ni demandes ni changements** : ce sera la version 2 (BPI Challenge 2014),
  seulement quand la version 1 marchera bien.
- **Aucun calcul de coût** en euros.
- **Aucune publication web du rapport** si la licence du compte étudiant ne le
  permet pas. Dans ce cas : une vidéo et des captures (vérification à l'étape 11).

## 3. Les exigences générales

- **Reproductible :** tout se relance depuis zéro avec des scripts (téléchargement,
  base Docker, SQL, modèle, simulation).
- **Gratuit :** aucun service payant.
- **Sûr :** aucun secret dans le dépôt, et aucune donnée brute sur GitHub.
- **Testé :** des tests de qualité des données et de calcul tournent sur GitHub
  Actions à chaque envoi.
- **Honnête :** chaque hypothèse est écrite, et chaque cible manquée est dite.

## 4. Les fiches des indicateurs (10)

Règles communes :
- les délais sont des **temps écoulés en heures**, mesurés de l'**ouverture**
  (`opened_at`) à la **résolution** (`resolved_at`), jamais jusqu'à la fermeture ;
- on utilise la **médiane** et le **90ᵉ centile** plutôt que la moyenne, parce
  que quelques tickets durent des milliers d'heures et tireraient la moyenne
  vers le haut ;
- les événements d'un incident sont ordonnés par heure de mise à jour, puis par `sys_mod_count`, puis par ligne du fichier (voir l'[étape 6](06_donnees.md)) ;
- une ligne sans équipe garde l'équipe précédente.

Les valeurs entre parenthèses sont des **premiers calculs en Python**. Le calcul
officiel sera fait en SQL à l'étape 7.

### I1. Taux de respect du SLA

| | |
|---|---|
| Définition | Part des incidents dont le SLA a été respecté |
| Formule | incidents avec `made_sla` = `true` sur la dernière ligne ÷ incidents |
| Unité | % (63,4 % sur la période) |
| Source | `made_sla`, dernière ligne de chaque incident |
| Piège | `true` = **respecté** (c'est l'inverse de la page officielle, voir la preuve à l'étape 2). Le verdict n'est écrit qu'à la fermeture : avant, la valeur ne veut rien dire |

### I2. Délai de résolution

| | |
|---|---|
| Définition | Temps écoulé entre l'ouverture et la résolution |
| Formule | médiane et 90ᵉ centile de (`resolved_at` − `opened_at`) |
| Unité | heures de calendrier |
| Source | `opened_at`, `resolved_at` |
| Piège | ce n'est pas du temps travaillé ; 1 546 incidents de la période n'ont pas de `resolved_at` : pour 1 543, on reprend l'heure de leur dernière ligne « Résolu », car `resolved_at` vaut toujours cette heure quand les deux existent (preuve à l'[étape 7](07_makigami.md)) ; les 3 autres, fermés sans résolution, sont exclus ; ne pas mesurer jusqu'à `closed_at`, qui ajoute environ 5 jours de fermeture automatique |

### I3. Volume d'incidents

| | |
|---|---|
| Définition | Nombre d'incidents ouverts par semaine |
| Formule | nombre d'incidents distincts par semaine de `opened_at` |
| Unité | incidents par semaine |
| Source | `number`, `opened_at` |
| Piège | les semaines du début et de la fin de la période sont incomplètes ; les incidents ouverts après le 31/05/2016 sont exclus (moins de 100 par mois) |

### I4. Indice ping-pong

| | |
|---|---|
| Définition | Nombre de passages d'une équipe à une autre pour un incident |
| Formule | nombre de changements de `assignment_group` entre deux lignes successives ; on publie la moyenne et la part des incidents avec 2 passages ou plus |
| Unité | passages par incident ; % |
| Source | `assignment_group`, dans l'ordre des événements |
| Piège | ce sont des passages **observés** : 37,1 % des incidents ont des mises à jour absentes. Ne pas confondre avec `reassignment_count`, qui compte aussi les changements de **personne** |

### I5. Taux de retour en arrière

| | |
|---|---|
| Définition | Part des incidents qui reviennent vers une équipe déjà visitée (A → B → A) ou qui sont rouverts après résolution |
| Formule | incidents avec au moins un retour d'équipe ou `reopen_count` > 0 ÷ incidents |
| Unité | % (10,5 % pour les retours d'équipe seuls) |
| Source | `assignment_group`, `reopen_count`, `incident_state` |
| Piège | un retour peut être normal (l'équipe d'origine valide la solution) ; un trou dans le journal peut cacher un retour |

### I6. Orientation juste du premier coup

| | |
|---|---|
| Définition | Part des incidents traités par une seule équipe du début à la fin |
| Formule | incidents avec une seule équipe observée ÷ incidents ayant au moins une équipe |
| Unité | % (61,1 %) |
| Source | `assignment_group` |
| Piège | 373 incidents n'ont jamais d'équipe et sont exclus ; si le début du parcours manque (34,2 % ne commencent pas en `New`), la première équipe peut nous échapper |

### I7. Temps écoulé par case du Makigami

| | |
|---|---|
| Définition | Temps passé dans une étape (état du ticket), pour une équipe donnée |
| Formule | pour chaque ligne : `sys_updated_at` de la ligne suivante − `sys_updated_at` de la ligne, attribué à l'état et à l'équipe de la ligne ; puis médiane et 90ᵉ centile par case (équipe × état) |
| Unité | heures de calendrier |
| Source | `sys_updated_at`, `incident_state`, `assignment_group` |
| Piège | si une mise à jour manque, le temps est mis dans la mauvaise case ; le temps après la résolution (fermeture automatique) est sorti du calcul ; une case avec peu de tickets est affichée grisée |

### I8. Part du temps en attente

| | |
|---|---|
| Définition | Part du délai de résolution passée dans un état `Awaiting…` (en attente de l'utilisateur, d'un fournisseur, d'un problème ou d'une preuve) |
| Formule | somme des temps passés en `Awaiting…` ÷ somme des délais de résolution |
| Unité | % |
| Source | I7 et I2 |
| Piège | ce n'est pas « du temps perdu » : on ne sait pas si l'horloge du SLA s'arrête pendant ces états. Le reste du temps n'est pas non plus « du travail » |

### I9. Qualité de l'alerte

| | |
|---|---|
| Définition | Capacité de l'alerte à classer en haut les tickets qui vont dépasser le SLA |
| Formule | précision moyenne, et rappel parmi les 20 % de tickets les plus risqués, sur mai 2016 ; comparées à la règle simple, avec un intervalle bootstrap à 95 % |
| Unité | sans unité (0 à 1) ; % |
| Source | prédictions du modèle, `made_sla` final |
| Piège | une information connue seulement après + 1 h ferait un modèle trop beau pour être vrai ; une seule période de test (mai) peut avoir été une période particulière |

### I10. Fiabilité du jumeau

| | |
|---|---|
| Définition | Capacité du jumeau, réglé sur mars-avril, à reproduire mai |
| Formule | écart relatif = \|délai médian simulé − délai médian réel\| ÷ délai médian réel ; et vérifier si la valeur réelle de mai tombe dans la fourchette simulée (5ᵉ au 95ᵉ centile sur au moins 100 simulations), pour I1 et I2 |
| Unité | % ; oui / non |
| Source | sorties de la simulation, I1 et I2 réels de mai |
| Piège | le jumeau démarre « vide », alors que le vrai service avait déjà des tickets en cours : on retire une période de chauffe du calcul. La taille et les horaires des équipes sont des hypothèses, et leurs variations sont montrées |

*Étape 9 : réglé sur mars-avril comme prévu, le jumeau échoue sur mai (délai médian
22 h au lieu de 2 h), à cause de la rupture de mars. Une variante réglée sur avril
seul, annoncée comme ajoutée après coup, atteint la cible : voir l'[étape 9](09_jumeau.md).*

Le **gain d'une action** n'est pas un 11ᵉ indicateur : c'est la différence de I1
et de I2 entre le jumeau sans action et le jumeau avec l'action, toujours en
fourchette.

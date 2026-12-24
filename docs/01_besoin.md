# Étape 1 : le besoin

## 1. L'utilisatrice

**La responsable de la performance d'un service informatique.** Exemple fictif :
*Nadia, chargée de la performance IT dans une entreprise industrielle. Elle suit
le support informatique : le centre de services (le premier niveau, qui reçoit
les demandes) et les équipes spécialisées (réseau, postes de travail,
applications…).* Chaque mois, elle présente à sa direction le respect des SLA et
propose des actions d'amélioration. Elle connaît le Lean, Excel et Power BI.
Elle n'est pas développeuse.

Autres lecteurs :

- **la direction**, qui veut savoir si la situation s'améliore et quelle action
  financer ;
- **les responsables d'équipe**, qui veulent savoir quels tickets ouverts
  risquent de dépasser leur délai.

## 2. Les mots à connaître

- **Incident** : une panne ou une gêne signalée par un utilisateur (« mon
  logiciel ne démarre plus »). Chaque incident est suivi dans un **ticket**.
- **Journal d'événements** : l'historique d'un ticket, ligne par ligne. Chaque
  mise à jour (ouverture, changement d'équipe, résolution, fermeture…) ajoute
  une ligne datée.
- **SLA** (*Service Level Agreement*, accord de niveau de service) : le délai
  maximal promis pour traiter un ticket. Un ticket « hors SLA » a dépassé ce
  délai.
- **Réaffectation** : un ticket passe d'une équipe à une autre. Quand il fait
  plusieurs allers-retours, on parle de **ping-pong**.
- **Lean** : une méthode d'amélioration qui cherche à supprimer les pertes de
  temps. **Gemba** : aller voir le travail là où il se fait. **Makigami** : une
  grande carte du processus, avec les équipes en lignes et les étapes en
  colonnes, qui montre où le temps se perd.
- **Jumeau numérique** : une simulation sur ordinateur qui se comporte comme le
  vrai service et permet de tester un changement sans risque.

## 3. Le problème

1. **La carte du processus est faite à la main.** Un atelier Makigami demande de
   réunir plusieurs équipes pendant des heures. La carte repose sur leurs
   souvenirs, et elle est déjà fausse quelques mois plus tard.
2. **On choisit une action sans savoir ce qu'elle va rapporter.** Mieux orienter
   les tickets dès l'ouverture ? Limiter les passages entre équipes ? Chaque
   action coûte du temps et de l'argent, et on ne voit son effet qu'après
   plusieurs mois.
3. **On découvre le dépassement de SLA trop tard**, quand le ticket est déjà hors
   délai. Plus rien n'est possible à ce moment-là.

## 4. Les décisions à prendre

| Qui | Décision | Quand |
|---|---|---|
| Nadia et la direction | **Quelle action Lean lancer en premier**, parmi 3 actions testées dans le jumeau (les 2 premières : meilleure orientation dès l'ouverture, moins de passages entre équipes ; la 3ᵉ sera fixée à l'étape 3) | une fois par trimestre |
| Responsables d'équipe | **Quels tickets ouverts traiter en priorité** parce qu'ils risquent de dépasser le SLA | chaque jour |

## 5. Les objectifs chiffrés

Ces cibles sont fixées **maintenant, avant d'avoir vu les résultats**. Ainsi, on
ne pourra pas les ajuster après coup pour qu'elles paraissent atteintes. Si une
cible est manquée, on l'écrira dans le README.

| Brique | Cible | Comment on la vérifie |
|---|---|---|
| Carte Makigami (SQL) | **100 %** des passages entre étapes comptés en SQL identiques à ceux de PM4Py | comparaison automatique (étape 7) |
| Alerte précoce | Faire **mieux qu'une règle simple** (par exemple « ticket déjà réaffecté 2 fois ») sur une période de test jamais vue par le modèle | mesure fixée à l'étape 3, résultat à l'étape 8 |
| Jumeau numérique | Sur la période de test, le délai médian réel et le taux réel de SLA tombent **dans la fourchette simulée**, avec un écart **≤ 15 %** sur le délai médian | étape 9 |
| Aide à la décision | Pour chacune des 3 actions, un gain estimé **en fourchette** sur le délai et sur le SLA, puis un classement des actions | étape 9, page « simulateur » de Power BI |
| Fiabilité du rapport | **15 sur 15** chiffres de Power BI identiques au SQL, et **20 tickets** vérifiés à la main | étape 11 |
| Démo | Changer d'action dans Power BI et voir la carte, le SLA et le délai changer, **en 90 secondes** | vidéo (étape 11) |

Pourquoi 15 % pour le jumeau : c'est un seuil que nous choisissons. Il est
raisonnable pour une simulation simple, mais il ne vient d'aucune norme.

Pourquoi aucune cible du type « +10 points de SLA » : on ne connaît pas encore le
niveau actuel du SLA dans les données. Fixer une cible sur un chiffre jamais
mesuré serait inventer. La simulation dira quel gain est **plausible**.

## 6. Ce que l'outil ne fait pas

- Il **ne mesure pas le temps travaillé.** Le journal donne l'heure des mises à
  jour, pas le temps passé sur un ticket. On écrit toujours **« temps
  écoulé »**.
- Il **ne classe pas les personnes.** On analyse les équipes et les étapes, pas
  les techniciens.
- Il **ne promet pas un gain.** Le jumeau donne une estimation, toujours sous
  forme de fourchette, et chaque hypothèse est écrite.
- Il **n'est pas branché sur un vrai outil de tickets.** Il travaille sur un
  journal public d'incidents issu de ServiceNow (selon la page de l'UCI :
  24 918 incidents et 141 712 lignes, chiffres que l'étape 2 vérifiera).
- Il **n'a aucun lien** avec une entreprise réelle. Nadia est un personnage
  inventé.

## 7. Les risques déjà connus

- **Le sens de la colonne `made_sla` est incertain.** Son nom suggère « SLA
  respecté », mais la page officielle parle de SLA dépassé. On vérifiera son sens
  avec les données avant tout calcul (étape 2).
- **On ne connaît ni les horaires ni la taille des équipes.** La simulation
  reposera sur des hypothèses, que l'on fera varier pour montrer leur effet.

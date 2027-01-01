# Périmètre et suite

Ce que le projet couvre, comment lire ses résultats, et ce qui vient ensuite.

## Ce que le projet couvre

- **Un service informatique, anonyme, de février à mai 2016.** Les noms des équipes sont codés.
- **Le temps écoulé, pas le temps travaillé** : le journal donne l'heure des mises à jour.
- **Des équipes, jamais des personnes.**
- **Un rapport Power BI** montré par la vidéo et les captures, car la publication web demande une licence Pro ou PPU. Le simulateur montre les 10 scénarios déjà calculés, sans relancer SimPy.

## Comment lire les résultats

| Sujet | À savoir |
|---|---|
| Données | 37 % des incidents ont des mises à jour absentes. |
| Mars 2016 | 60 % des incidents sont hors SLA, contre 23 % en avril et en mai. Les données n'expliquent pas cet écart, et le jumeau ne sait pas le reproduire. |
| Alerte | AUC de 0,695, sur un seul mois de test. Parmi les tickets signalés, un sur trois ne dépassera pas le SLA. Le modèle ne connaît pas le délai promis par priorité. |
| Hypothèses du jumeau | Les horaires et la taille des équipes sont inconnus, et les actions sont modélisées de façon optimiste. Par exemple, A suppose que l'équipe qui résout n'avait pas besoin du travail des autres. |
| Fourchettes du jumeau | Elles mesurent le hasard des tirages, pas l'erreur des hypothèses. C'est pourquoi il y a 3 niveaux d'efficacité et des variantes. |
| Réglage du jumeau | Un mois de réglage (avril) et un mois de vérification (mai). |
| Cause et lien | Un ticket qui attend l'utilisateur est peut-être déjà un ticket difficile. Le jumeau suppose que le reste de son parcours ne change pas. |
| Vérifications | 23 tickets relus un par un, et 15 chiffres comparés au SQL, pas toutes les mesures. |
| Affichage | Les grands nombres des cartes s'affichent en milliers (« 25K »). Le format PBIR est en préversion dans Power BI Desktop. |

## La suite

1. Aller voir sur le terrain (Gemba), puis essayer une seule action.
2. Appliquer la méthode aux demandes et aux changements (BPI Challenge 2014).

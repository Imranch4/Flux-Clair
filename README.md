# Flux Clair : le jumeau numérique d'un service informatique

> 🚧 Projet en construction.

**But :** tester une amélioration du traitement des incidents sur ordinateur, **avant** de la faire en vrai, et savoir laquelle fait gagner le plus de temps.

Trois briques prévues :

1. **Makigami automatique** : la carte du processus est calculée à partir de l'historique des tickets, et non dessinée à la main en atelier.
2. **Jumeau numérique** : une simulation du service, réglée sur les données réelles, pour tester une action Lean et voir son effet sur les délais et le SLA (sous forme de fourchette).
3. **Alerte précoce** : pour chaque ticket ouvert, le risque de dépasser le SLA, avec la raison.

## Documents du projet

1. [Le besoin](docs/01_besoin.md) : l'utilisatrice, son problème, ses décisions et les objectifs chiffrés

## Données

Journal d'incidents réel, issu de ServiceNow, publié en accès libre par l'UCI Machine Learning Repository. La citation complète des auteurs et la licence seront ajoutées après leur vérification (étape 2).

## Avertissement

Projet personnel d'apprentissage, réalisé pour un portfolio. Il n'a **aucun lien officiel** avec Framatome ni avec ServiceNow. Les noms de marques appartiennent à leurs propriétaires.

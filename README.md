# Flux Clair : le jumeau numérique d'un service informatique

> 🚧 Projet en construction.

**But :** tester une amélioration du traitement des incidents sur ordinateur, **avant** de la faire en vrai, et savoir laquelle fait gagner le plus de temps.

Trois briques prévues :

1. **Makigami automatique** : la carte du processus est calculée à partir de l'historique des tickets, et non dessinée à la main en atelier.
2. **Jumeau numérique** : une simulation du service, réglée sur les données réelles, pour tester une action Lean et voir son effet sur les délais et le SLA (sous forme de fourchette).
3. **Alerte précoce** : pour chaque ticket ouvert, le risque de dépasser le SLA, avec la raison.

## Documents du projet

1. [Le besoin](docs/01_besoin.md) : l'utilisatrice, son problème, ses décisions et les objectifs chiffrés
2. [La faisabilité](docs/02_faisabilite.md) : licence, dates, valeurs manquantes, doublons, et ce que les données ne permettent pas de savoir
3. [Le cahier des charges](docs/03_cahier_des_charges.md) : ce que fait la version 1 et ce qu'elle ne fait pas, les 3 actions Lean testées, la règle de jugement de l'alerte et les 10 fiches d'indicateurs
4. [L'architecture](docs/04_architecture.md) : le schéma, les couches de la base, le rôle de chaque outil et les choix à défendre
5. [L'organisation](docs/05_organisation.md) : les 43 tâches dans GitHub Projects et les habitudes de travail
6. [Les données](docs/06_donnees.md) : PostgreSQL dans Docker, nettoyage, schéma en étoile et tests de qualité
7. [La carte Makigami](docs/07_makigami.md) : équipes × étapes en SQL, temps écoulé, retours en arrière, ping-pong, et contrôle à 100 % avec PM4Py
8. [L'alerte précoce](docs/08_alerte.md) : risque de dépasser le SLA 1 h après l'ouverture, sans fuite d'information, comparé à une règle simple
9. [Le jumeau numérique](docs/09_jumeau.md) : simulation SimPy réglée sur les données réelles, vérifiée sur mai 2016, hypothèses et effet de 3 actions Lean, en fourchette
10. [Le rapport Power BI](docs/10_power_bi.md) : modèle, 45 mesures DAX vérifiées contre le SQL, 4 pages (Direction, Makigami, Tickets à risque, Simulateur), la [fiche A3](docs/livrables/fiche_a3.pdf) et [5 diapositives en anglais](docs/livrables/slides_en.pdf)

## Données

Journal d'incidents réel, issu de ServiceNow et rendu anonyme : 24 918 incidents, 141 712 lignes, 36 colonnes, ouverts surtout entre mars et mai 2016.

> Amaral, C., Fantinato, M., & Peres, S. (2018). *Incident management process enriched event log* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C57S4H

Licence : [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/). Les données ne sont pas copiées dans ce dépôt. Le script les télécharge depuis l'UCI et vérifie leur empreinte SHA-256.

## Lancer le projet

Prérequis : Python 3.13 et Docker Desktop. Copie `.env.example` en `.env` et mets-y un mot de passe.

```
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
docker compose up -d
python src/telecharger_donnees.py
python src/construire_base.py
python src/alerte.py
python src/jumeau.py
python -m pytest
```

Rapport : ouvrir `powerbi/Flux Clair.pbip` dans Power BI Desktop, puis **Actualiser**. Fiche A3 et diapositives : `python outils/creer_livrables.py`.

Analyses des étapes 2 et 3 : `python src/faisabilite.py` et `python src/cadrage.py`. Carte Makigami : `python src/exporter_makigami.py` et contrôle `python src/controle_pm4py.py`.

## Le sens de `made_sla` : la preuve

La page officielle décrit `made_sla` comme indiquant si l'incident a **dépassé** le SLA. Les données montrent l'inverse : **`true` = SLA respecté, `false` = SLA dépassé**.

- Pour chaque priorité, les incidents `false` sont beaucoup plus lents. Par exemple, en priorité 3, le délai médian entre ouverture et résolution est de 212,9 h pour les incidents `false` (8 136 incidents), contre 1,1 h pour les incidents `true` (13 874 incidents).
- La valeur vaut `true` par défaut et ne passe à `false` qu'une seule fois, sans jamais revenir à `true`.
- Ce passage à `false` est écrit sur la ligne de **fermeture** du ticket (9 113 incidents sur 9 115). Le journal donne donc le verdict final, pas le moment du dépassement.

Résultat : 9 115 incidents sur 24 918 (36,6 %) ont dépassé leur SLA. Le détail est dans [la page de faisabilité](docs/02_faisabilite.md#7-le-sens-de-made_sla--la-preuve).

## Vocabulaire

Le journal enregistre l'heure de chaque mise à jour, pas le temps passé sur un ticket. Ce projet parle donc toujours de **temps écoulé**, jamais de temps travaillé.

## Avertissement

Projet personnel d'apprentissage, réalisé pour un portfolio. Il n'a **aucun lien officiel** avec Framatome ni avec ServiceNow. Les noms de marques appartiennent à leurs propriétaires.

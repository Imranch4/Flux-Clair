# Étape 5 : l'organisation

## 1. Comment le travail est suivi

Chaque tâche est une **issue** GitHub : une fiche avec un titre, une description
et un état (ouverte ou fermée). Les issues sont rangées dans un tableau
**GitHub Projects** nommé « Flux Clair » (privé pour l'instant), avec trois
colonnes :

| Colonne | Sens |
|---|---|
| **Todo** | à faire |
| **In Progress** | en cours (une seule tâche à la fois, idéalement) |
| **Done** | terminé |

Chaque issue porte une **étiquette** qui indique son étape, par exemple
`étape 7 - Makigami SQL`. L'étiquette `plus tard` regroupe ce qui viendra après
la version 1.

Chaque description renvoie au cahier des charges : les fonctions **F1 à F7** et
les indicateurs **I1 à I10**. Ainsi, on sait quand une tâche est vraiment finie.

## 2. La liste des tâches

**43 tâches**, dont 7 terminées (étapes 0 à 5). La liste complète est dans
[outils/taches.py](../outils/taches.py).

| Étape | Issues | Contenu |
|---|---|---|
| 0 à 5 | #1 à #7 | préparation, besoin, faisabilité (2 tâches), cahier des charges, architecture, organisation : **faites** |
| 6. Données | #8 à #13 | PostgreSQL dans Docker, schémas `brut` et `propre`, schéma en étoile, tests de qualité, GitHub Actions |
| 7. Makigami SQL | #14 à #17 | cases du Makigami, passages, retours et ping-pong, indicateurs généraux, contrôle PM4Py |
| 8. Alerte précoce | #18 à #22 | informations connues à + 1 h, règle simple, modèle, comparaison, raisons |
| 9. Jumeau numérique | #23 à #27 | hypothèses, jumeau SimPy, vérification sur mai, effet des hypothèses, 3 actions Lean |
| 10. Power BI et décision | #28 à #35 | connexion, relations et mesures DAX, 4 pages, fiche A3, 5 diapositives |
| 11. Évaluation et mise en ligne | #36 à #42 | 15 chiffres contrôlés, 20 tickets vérifiés à la main, bilan du jumeau, licence Power BI, README, vidéo, passage en public |
| Plus tard | #43 | version 2 avec les changements (BPI Challenge 2014) |

L'étape 12 (candidature) n'a volontairement **aucune tâche dans GitHub**.

## 3. Les habitudes de travail

- **Avant de commencer une tâche**, on la passe dans **In Progress**.
- **Un commit par étape**, quand l'étape fonctionne et que les tests passent.
- **Fermer une tâche depuis un commit** : si le message du commit contient
  `Closes #12`, GitHub ferme l'issue n° 12 au moment du `git push`. On peut en
  fermer plusieurs : `Closes #8, closes #9`.
- **Une tâche est terminée** quand le code fonctionne, que le commit est poussé
  et que la fonction ou l'indicateur cité dans sa description est vérifié.

## 4. Recréer les tâches (si besoin)

Depuis le dossier du projet, dans le terminal :

```
gh auth login --hostname github.com --git-protocol https --web --scopes project
python outils\creer_taches_github.py --simulation
python outils\creer_taches_github.py
```

La connexion `gh auth login` se fait dans le navigateur. Aucun mot de passe n'est
tapé dans le terminal ni enregistré dans le projet.

Le script ne recrée pas une tâche qui existe déjà. Un **verrou** (le fichier
`outils/.creation_en_cours`) l'empêche de tourner deux fois en même temps, ce
qui créerait des doublons.

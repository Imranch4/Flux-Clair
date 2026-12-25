# Flux Clair : le jumeau numérique d'un service informatique

[![CI](https://github.com/Imranch4/Flux-Clair/actions/workflows/ci.yml/badge.svg)](https://github.com/Imranch4/Flux-Clair/actions/workflows/ci.yml)

*[English version below](#english-version)*

> **Projet personnel d'apprentissage**, réalisé pour un portfolio. Il n'a **aucun lien
> officiel** avec Framatome ni avec ServiceNow. Les données sont un journal public et anonyme,
> **issu de ServiceNow**.

**Le but :** tester une amélioration du traitement des incidents **sur ordinateur, avant de
la faire en vrai**, et savoir laquelle fait gagner le plus de temps.

Le projet a 3 briques :

1. **Une carte Makigami calculée automatiquement :** équipes en lignes, étapes en colonnes.
   Elle montre où le temps s'écoule, à partir de l'historique des tickets, au lieu d'un
   atelier où l'on dessine la carte à la main.
2. **Un jumeau numérique :** une simulation du service, réglée sur les données réelles. Elle
   teste 3 actions Lean et donne leur effet sur le délai et le SLA, **toujours en
   fourchette**.
3. **Une alerte précoce :** 1 h après l'ouverture d'un ticket, elle donne son risque de
   dépasser le SLA et les 3 raisons de ce risque.

![Le simulateur : on choisit une action, la carte, le SLA et le délai changent](docs/captures/4_simulateur.png)

▶️ **[Vidéo de démonstration (90 s, sans son)](docs/captures/demo_90s.mp4)** : on choisit une
action dans Power BI, puis la carte, le SLA et le délai changent.

## Les résultats

**Ce que montre la carte** (24 644 incidents ouverts du 29/02 au 31/05/2016) :
- **38,6 %** du temps écoulé avant la résolution est de l'**attente**, dont 29,6 points en
  attente de l'utilisateur ;
- seuls **61,1 %** des incidents restent dans une seule équipe. Le taux de dépassement passe
  de 25,8 % (une équipe) à 75,1 % (4 passages entre équipes ou plus) ;
- la carte SQL est **identique à 100 %** à celle recalculée par PM4Py.

**L'alerte précoce** (testée une seule fois, sur mai 2016, jamais vu par le modèle) :

| | Précision moyenne | Précision sur les 20 % les plus risqués | Part des dépassements trouvés |
|---|---:|---:|---:|
| **Modèle** (arbres boostés) | **0,633** | **67,0 %** | **33,0 %** |
| Règle simple | 0,426 | 44,0 % | 21,7 % |
| Hasard | 0,406 | 40,6 % | 20,0 % |

Le modèle fait mieux que la règle simple : l'écart de précision moyenne est de +0,188 à
+0,229, avec 95 % de confiance. Mais son AUC (0,695) reste modeste.

**Le jumeau numérique.** Il est réglé sur avril, puis vérifié sur mai 2016 :
- délai médian : **2,29 h simulées pour 2,03 h réelles** (+13,2 % d'écart, la cible était
  15 % au plus) ;
- SLA : 78,3 % simulés pour 77,5 % réels, **juste hors de la fourchette**.

Gain de SLA de chaque action, en points (médiane de 100 simulations, et fourchette du
5ᵉ au 95ᵉ centile) :

| Action Lean | Efficacité 25 % | 50 % | 75 % |
|---|---|---|---|
| A. Bonne équipe dès l'ouverture | +1,0 [0,8 ; 1,2] | +2,0 [1,8 ; 2,4] | +3,1 [2,8 ; 3,4] |
| B. Fin du ping-pong | +0,3 [0,2 ; 0,4] | +0,6 [0,5 ; 0,8] | +1,0 [0,8 ; 1,2] |
| C. Check-list à l'ouverture | +1,5 [1,3 ; 1,8] | +3,0 [2,7 ; 3,3] | +4,5 [4,1 ; 4,9] |

**Lecture :** B pèse peu. A et C dépendent de leur efficacité réelle, que les données ne
donnent pas. La suite logique n'est donc pas un calcul de plus, c'est un **Gemba** : aller
voir sur le terrain, puis essayer une seule action.

**La fiabilité :**
- **15 chiffres sur 15** du rapport Power BI sont identiques au SQL. Ce contrôle a d'abord
  laissé passer un défaut, trouvé ensuite sur une capture, puis corrigé.
- **23 tickets sur 23** ont été vérifiés à la main dans le journal brut.
- Des tests automatiques tournent à chaque envoi sur GitHub.

**Les objectifs fixés avant les résultats :** 5 sont atteints sur 6. Le jumeau n'est juste
qu'**en partie**. Le protocole écrit d'abord (réglage sur mars-avril) a échoué : le réglage
sur avril est une variante ajoutée après avoir vu une rupture des données en mars 2016. Le
détail est dans [l'évaluation](docs/11_evaluation.md).

## Le rapport Power BI : 4 pages

| Direction | Makigami |
|---|---|
| ![Page Direction](docs/captures/1_direction.png) | ![Page Makigami](docs/captures/2_makigami.png) |
| **Tickets à risque** | **Simulateur** |
| ![Page Tickets à risque](docs/captures/3_tickets_a_risque.png) | ![Page Simulateur](docs/captures/4_simulateur.png) |

La licence Power BI de l'auteur est gratuite. Or la publication sur le web demande une
licence Pro : le rapport est donc montré par ces captures et la vidéo. On peut aussi l'ouvrir
dans Power BI Desktop (voir plus bas).

Pour une décision : la [fiche A3](docs/livrables/fiche_a3.pdf) (en français) et
[5 diapositives pour un comité de décision](docs/livrables/slides_en.pdf) (en anglais).

## Les outils

| Étape | Outils |
|---|---|
| Base de données | PostgreSQL 17 dans Docker, SQL (schéma en étoile) |
| Carte Makigami | SQL, contrôle avec PM4Py |
| Alerte précoce | Python, scikit-learn |
| Jumeau numérique | Python, SimPy |
| Rapport | Power BI (Power Query, DAX, modèle en format PBIP). Relations et 45 mesures créées avec le serveur MCP « Power BI Modeling » de Microsoft |
| Qualité | pytest, GitHub Actions |

## Les documents du projet

1. [Le besoin](docs/01_besoin.md) : l'utilisatrice, ses décisions et les objectifs chiffrés
2. [La faisabilité](docs/02_faisabilite.md) : licence, dates, valeurs manquantes, et ce que les données ne permettent pas de savoir
3. [Le cahier des charges](docs/03_cahier_des_charges.md) : les 3 actions Lean, la règle de jugement de l'alerte, les fiches d'indicateurs
4. [L'architecture](docs/04_architecture.md) : les couches de la base et le rôle de chaque outil
5. [L'organisation](docs/05_organisation.md) : les 43 tâches dans GitHub Projects
6. [Les données](docs/06_donnees.md) : nettoyage, schéma en étoile et tests de qualité
7. [La carte Makigami](docs/07_makigami.md) : temps écoulé, retours en arrière, ping-pong, contrôle à 100 % avec PM4Py
8. [L'alerte précoce](docs/08_alerte.md) : risque à +1 h, sans fuite d'information, comparé à une règle simple
9. [Le jumeau numérique](docs/09_jumeau.md) : hypothèses, vérification sur mai, effet des 3 actions
10. [Le rapport Power BI](docs/10_power_bi.md) : modèle, mesures, pages, fiche A3 et diapositives
11. [L'évaluation](docs/11_evaluation.md) : 15 chiffres contre le SQL, 23 tickets vérifiés à la main, écart entre le jumeau et la réalité, limites

## Lancer le projet

Prérequis : Python 3.13, Docker Desktop et, pour le rapport, Power BI Desktop (gratuit, sous
Windows). Copie `.env.example` en `.env` et mets-y un mot de passe de ton choix.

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

Ensuite, ouvre `powerbi/Flux Clair.pbip` dans Power BI Desktop et clique sur **Actualiser**.
Les autres commandes sont dans chaque document d'étape.

## Le sens de `made_sla` : la preuve

La page officielle décrit `made_sla` comme indiquant si l'incident a **dépassé** le SLA. Les
données montrent l'inverse : **`true` = SLA respecté, `false` = SLA dépassé**.

- Pour chaque priorité, les incidents `false` sont beaucoup plus lents. Par exemple, en
  priorité 3, le délai médian est de 212,9 h pour les incidents `false` (8 136 incidents),
  contre 1,1 h pour les incidents `true` (13 874 incidents).
- La valeur vaut `true` par défaut, et ne passe à `false` qu'une seule fois, sans jamais
  revenir à `true`.
- Ce passage à `false` est écrit sur la ligne de **fermeture** du ticket (9 113 incidents sur
  9 115). Le journal donne donc le verdict final, pas le moment du dépassement.

Le détail est dans [la page de faisabilité](docs/02_faisabilite.md#7-le-sens-de-made_sla--la-preuve).

## Les limites

- Un seul service, anonyme, sur 3 mois de 2016. Les noms des équipes sont codés.
- Le journal donne l'heure des mises à jour : on parle toujours de **temps écoulé**, jamais
  de temps travaillé.
- La chute de mars 2016 (60 % hors SLA) n'est pas expliquée par les données.
- Le jumeau repose sur des hypothèses (horaires et taille des équipes inconnus, actions
  modélisées de façon optimiste). Ses fourchettes ne mesurent que le hasard des tirages.
- L'alerte est modeste (AUC 0,695) et n'a été testée que sur un mois.
- Aucune personne n'est analysée ni classée : le niveau le plus fin est l'équipe.

La liste complète est dans [l'évaluation](docs/11_evaluation.md#6-toutes-les-limites-au-même-endroit).

## Les données et la licence

> Amaral, C., Fantinato, M., & Peres, S. (2018). *Incident management process enriched event
> log* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C57S4H

Les données sont sous licence [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).
Elles ne sont pas copiées dans ce dépôt : le script les télécharge depuis l'UCI et vérifie
leur empreinte SHA-256.

Le code est sous [licence MIT](LICENSE). PM4Py, utilisé seulement par le script de contrôle,
garde sa propre licence (AGPL v3).

---

## English version

**Flux Clair: a digital twin of an IT incident service.**

> **Personal learning project** for a portfolio. It has **no official link** with Framatome
> or ServiceNow. The data is a public, anonymised incident log, **data from ServiceNow**.

**The goal:** test an improvement of incident handling **on a computer before doing it for
real**, and find which one saves the most time.

The project has three parts:

1. **An automatic Makigami map:** teams in rows, stages in columns. It shows where the time
   goes, and it is computed from the ticket history instead of being drawn by hand in a
   workshop.
2. **A digital twin:** a SimPy simulation of the service, tuned on real data. It tests three
   Lean actions and gives their effect on delay and SLA, **always as a range**.
3. **An early warning:** one hour after a ticket opens, it gives its risk of breaching the
   SLA, with the 3 main reasons.

▶️ **[Demo video (90 s, no sound)](docs/captures/demo_90s.mp4)**: pick an action in Power BI,
and the map, the SLA and the delay change.

### Key results

- **Where time goes:** 38.6 % of the elapsed time before resolution is waiting, including
  29.6 points waiting for the user. Only 61.1 % of incidents stay with one team. The SQL map
  matches PM4Py at 100 %.
- **Early warning** (tested once, on May 2016, never seen by the model): among the riskiest
  20 % of tickets, 67.0 % really breach (40.6 % by chance, 44.0 % with a simple rule). The
  model finds 33.0 % of all breaches. Average precision is 0.633, against 0.426 for the
  simple rule (95 % CI of the gap: +0.188 to +0.229). Its AUC (0.695) is modest.
- **Digital twin**, tuned on April and checked on May:
  - median delay: 2.29 h simulated vs. 2.03 h real (+13.2 %, the target was 15 % at most);
  - SLA: 78.3 % simulated vs. 77.5 % real, just outside the range.
- **Simulated SLA gain** at 25 / 50 / 75 % efficacy:
  - A, first-time-right routing: +1.0 / +2.0 / +3.1 points;
  - B, no ping-pong: +0.3 / +0.6 / +1.0 points;
  - C, opening check-list: +1.5 / +3.0 / +4.5 points.

  B matters little. The ranking of A and C depends on their real efficacy, so the next step
  is a Gemba (going to see the work on site), then a pilot of one action.
- **Reliability:**
  - 15 out of 15 Power BI figures match SQL. This check first missed a defect, which was
    then found on a screenshot and fixed.
  - 23 out of 23 tickets were checked by hand in the raw log.
  - Automated tests run in CI.
- **Targets set before the results:** 5 out of 6 are met. The twin is only **partly**
  accurate. The original protocol (tuning on March-April) failed: the April tuning is a
  variant added after a data break was seen in March 2016.

### Power BI report

The 4 pages are Direction, Makigami, Tickets at risk and Simulator (screenshots above, in
French). Web publishing needs a Pro licence, and the author's licence is free, so the report
is shown through screenshots and the video. You can also open `powerbi/Flux Clair.pbip` in
Power BI Desktop.

Decision material: [5 slides for a decision committee (English)](docs/livrables/slides_en.pdf)
and an [A3 sheet (French)](docs/livrables/fiche_a3.pdf).

### Tools

PostgreSQL 17 (Docker), SQL star schema, Python, SimPy, scikit-learn, PM4Py (check only),
Power BI (Power Query, DAX, PBIP format). The relationships and 45 measures were created with
Microsoft's "Power BI Modeling" MCP server. Tests: pytest and GitHub Actions.

### Run it

You need Python 3.13 and Docker Desktop. Copy `.env.example` to `.env` and set a password.
Then run the commands of the French section above, open `powerbi/Flux Clair.pbip` in Power BI
Desktop, and click **Refresh**.

### Limits

- One anonymised service, over 3 months of 2016.
- **Elapsed time, not worked time.**
- The March 2016 drop is unexplained.
- The twin relies on stated assumptions, and its ranges only measure sampling randomness.
- The alert is modest, and it was tested on a single month.
- No person is analysed or ranked.

### Data and licence

Amaral, C., Fantinato, M., & Peres, S. (2018). *Incident management process enriched event
log* [Dataset]. UCI Machine Learning Repository. https://doi.org/10.24432/C57S4H, licensed
under CC BY 4.0. The data is not copied in this repository: a script downloads it.

The code is under the [MIT licence](LICENSE). PM4Py keeps its own licence (AGPL v3).

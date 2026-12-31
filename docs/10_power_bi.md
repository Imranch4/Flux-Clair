# Étape 10 : le rapport Power BI et l'aide à la décision

**But :** montrer les 3 briques dans un seul rapport, en 4 pages. Quand on choisit une
action dans le simulateur, la carte, le SLA et le délai changent.

**Ce qui est livré :**

| Livrable | Fichier |
|---|---|
| Le projet Power BI (format PBIP, lisible dans Git) | [powerbi/Flux Clair.pbip](../powerbi/Flux%20Clair.pbip) |
| La fiche A3 (français, 1 page A3) | [docs/livrables/fiche_a3.pdf](livrables/fiche_a3.pdf) |
| 5 diapositives pour un comité de décision (anglais) | [docs/livrables/slides_en.pdf](livrables/slides_en.pdf) |
| Le script qui écrit les 3 dernières pages du rapport | [outils/creer_pages_powerbi.py](../outils/creer_pages_powerbi.py) |
| Le script qui fabrique la fiche A3 et les diapositives | [outils/creer_livrables.py](../outils/creer_livrables.py) |

## 1. La connexion à la base

- **Mode Import** : Power BI copie les tables de PostgreSQL. Le rapport s'ouvre donc
  sans la base, et il reste rapide.
- **Format PBIP** : le modèle est enregistré en fichiers texte (TMDL pour le modèle,
  PBIR pour les pages). Chaque changement se voit dans Git, ligne par ligne.
- **Le mot de passe** est saisi dans Power BI seulement. Il n'est écrit dans aucun
  fichier du dépôt. Le fichier `.pbix` et le cache local du modèle sont dans le
  `.gitignore`.
- **La table des dates** est limitée à la période étudiée (29 février au 31 mai 2016,
  93 jours), par une étape Power Query. Sans ce filtre, la liste des mois montrait
  aussi des mois de 2017, sans aucun incident.

## 2. Le modèle : 17 tables

Le modèle suit le schéma en étoile de l'étape 6. Les tables des étapes 7, 8 et 9 s'y
rattachent.

| Table Power BI | Table SQL | Contenu |
|---|---|---|
| Incidents | `etoile.fait_incident` | 1 ligne par incident (table de faits) |
| Dates, Priorités, Catégories, Canaux, Étapes | `etoile.dim_*` | les dimensions |
| Passages | `makigami.passage` | chaque passage d'un incident dans une case (équipe × étape) |
| Équipes, Lignes de la carte | `makigami.ligne_equipe`, `makigami.dim_ligne` | les 12 lignes de la carte, dans l'ordre |
| Parcours, Flèches | `makigami.parcours_incident`, `makigami.fleche` | ping-pong et retours en arrière |
| Indicateurs SQL | `makigami.indicateur` | les indicateurs calculés en SQL, pour la vérification |
| Alertes | `alerte.score` | le risque des 4 105 tickets de mai et leurs 3 raisons |
| Scénarios, Résultats simulés, Carte simulée, Vérification du jumeau | `jumeau.*` | les sorties du jumeau |

**Les relations** (15, dont 14 actives) vont toutes des faits vers les dimensions, dans un
seul sens de filtre. Une relation est volontairement inactive : la priorité **à
l'ouverture** (la relation active est la priorité finale, celle du verdict SLA).

## 3. Le serveur MCP de Microsoft

Les relations (créées, ou corrigées quand Power BI les avait devinées) et les 45 mesures
DAX ont été faites avec le serveur MCP officiel de Microsoft
**Power BI Modeling** (`@microsoft/powerbi-modeling-mcp` 1.0.2, licence MIT plus conditions
d'utilisation de Microsoft, acceptées par l'utilisateur). Il se branche sur le modèle
ouvert dans Power BI Desktop.

- **Avant tout changement**, le modèle a été sauvegardé (copie du `.pbix` et du dossier
  TMDL), hors du dépôt.
- Le serveur **ne crée pas les pages**. Les 4 pages ont donc été faites autrement : la
  page Direction dans Power BI Desktop, les 3 autres par un script qui écrit les fichiers PBIR
  (`outils/creer_pages_powerbi.py`).

## 4. Les 45 mesures DAX, rangées en 4 dossiers

| Dossier | Exemples |
|---|---|
| 1. Direction (14) | Taux de respect du SLA, Délai médian (h), Délai 90e centile (h), Incidents par semaine complète, Passages entre équipes par incident |
| 2. Makigami (5) | Heures écoulées, Part du temps, Temps médian par passage (h), Case à faible effectif |
| 3. Alerte (5) | Tickets notés, Tickets signalés, Précision des alertes, Dépassements trouvés |
| 4. Simulateur (21) | SLA simulé, Gain de SLA (points), Fourchette du gain de SLA, Heures gagnées par case, SLA réel de mai |

**Le simulateur montre toujours une fourchette.** Chaque résultat simulé a 3 mesures :
le bas (5ᵉ centile des 100 simulations), le milieu (médiane) et le haut (95ᵉ centile). Les
mesures « Fourchette… » écrivent le texte, par exemple « +2,8 à +3,4 points ».

**Un piège évité.** Le simulateur a 2 choix : l'action et l'hypothèse. Une hypothèse
n'existe que pour certaines actions (le coût de la check-list ne concerne que C). La
première version montrait alors, sans rien dire, le résultat de base. Les mesures lisent
maintenant l'hypothèse sans le filtre des scénarios. Si le couple n'a pas été simulé, la
page affiche « non simulé pour cette hypothèse ».

## 5. La vérification : DAX = SQL

Avant de construire les pages, chaque indicateur de l'étape 7 a été recalculé en DAX et
comparé à la table SQL `makigami.indicateur`. **Les 12 valeurs sont identiques.**

| Indicateur | SQL | DAX |
|---|---:|---:|
| I1 Taux de respect du SLA | 0,63399 | 0,63399 |
| I2a Délai médian (h) | 15,75 | 15,75 |
| I2b Délai 90ᵉ centile (h) | 359,6833 | 359,6833 |
| I2c Résolutions déduites | 1 543 | 1 543 |
| I2d Fermés sans résolution | 3 | 3 |
| I3 Incidents par semaine complète | 1 844 | 1 844 |
| I4a Passages entre équipes par incident | 0,76514 | 0,76514 |
| I4b Part avec 2 passages ou plus | 0,17071 | 0,17071 |
| I5a Part avec retour en arrière | 0,11256 | 0,11256 |
| I5b Part avec retour vers une équipe déjà vue | 0,10530 | 0,10530 |
| I6 Part traitée par une seule équipe | 0,61085 | 0,61085 |
| I8 Part du temps en attente | 0,38568 | 0,38568 |

Les mesures de l'alerte et du jumeau donnent aussi les chiffres des étapes 8 et 9 :
précision 0,6699, rappel 0,3299, 821 tickets signalés, SLA simulé de référence 78,3165 %,
SLA réel de mai 77,5173 %, délai médian réel de mai 2,025 h.

La vérification complète (15 chiffres du rapport contre le SQL, et 20 tickets vérifiés
un par un) est faite à l'étape 11.

## 6. Les 4 pages

| Page | Pour qui | Ce qu'elle montre |
|---|---|---|
| **Direction** | la direction | SLA, délais, volume, et la tendance par semaine. Le total (63,4 %) mélange un mois de mars très mauvais (39,9 %) et deux mois stables (76,7 % et 77,5 %) : la courbe le montre. |
| **Makigami** | Nadia et les équipes | la carte : 12 lignes (équipes) × étapes, en part du temps écoulé, plus rouge quand le temps est long ; les flèches entre équipes ; le ping-pong et les retours en arrière |
| **Tickets à risque** | les responsables d'équipe | les tickets de mai triés par risque, avec leurs 3 raisons et ce qui s'est vraiment passé |
| **Simulateur** | Nadia et la direction | on choisit une action et son efficacité (25, 50 ou 75 %) : la carte simulée, le SLA et le délai changent, toujours en fourchette ; une 2ᵉ liste choisit l'hypothèse (base, charge forte, coût de la check-list…) |

Sur la page Makigami, on lit des **équipes et des étapes**, jamais des personnes. Les
noms d'équipes sont codés dans les données.

## 7. La fiche A3 et les 5 diapositives

- **La fiche A3** suit le plan Lean classique : contexte, situation actuelle, objectif,
  analyse des causes, contre-mesures, plan d'action, suivi. Elle ne fixe pas un gain
  promis : elle dit que le jumeau juge plausible +0,3 à +4,5 points selon l'action et
  son efficacité.
- **Les 5 diapositives** (en anglais) sont faites pour un comité de décision : le
  message, le problème, où le temps se perd, ce que dit le jumeau, et la décision
  demandée (un Gemba, puis un essai d'une seule action).
- Les deux documents sont écrits en HTML par `outils/creer_livrables.py`, puis imprimés
  en PDF par Microsoft Edge. Les chiffres du jumeau sont lus dans
  `docs/resultats/09_jumeau.json`, pour éviter les erreurs de recopie. Chaque page a été
  vérifiée sur une capture d'écran avant la publication.

## 8. Les limites

- **Publier le rapport sur le web demande une licence Power BI Pro ou PPU.** Le compte
  étudiant a été vérifié à l'étape 11 : sa licence est gratuite. La démo est donc une vidéo et
  des captures (voir [l'évaluation](11_evaluation.md#4-la-publication-sur-le-web)).
- **Le rapport lit des résultats calculés à l'avance.** Le simulateur ne relance pas
  SimPy : il montre les 10 scénarios et leurs hypothèses déjà simulés à l'étape 9.
- **Les pages écrites par script** utilisent le format PBIR, en préversion dans la version
  de Power BI Desktop utilisée ici. Une future version de Power BI pourrait demander de
  les réenregistrer.

## 9. Pour rouvrir le rapport

1. Lancer la base (`docker compose up -d`) et reconstruire les tables (voir le README).
2. Dans Power BI Desktop, activer la préversion « Enregistrer au format Power BI Project
   (.pbip) » si elle ne l'est pas.
3. Ouvrir `powerbi/Flux Clair.pbip`, puis cliquer sur **Actualiser**. Power BI demande le
   mot de passe de la base la première fois.
4. Pour refaire la fiche A3 et les diapositives : `python outils/creer_livrables.py`.

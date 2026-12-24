# Étape 4 : l'architecture

## 1. Le schéma

Les données vont **dans un seul sens** : de la source vers la base, de la base
vers les analyses, des analyses vers la base, puis vers Power BI. Power BI ne
fait que lire. Tous les calculs importants sont faits en SQL ou en Python, là où
ils sont versionnés et testés.

```mermaid
flowchart LR
    UCI["UCI n° 498<br/>journal d'incidents<br/>(zip, CC BY 4.0)"]
    DL["telecharger_donnees.py<br/>vérifie l'empreinte SHA-256"]

    subgraph PG["PostgreSQL 17 (dans Docker)"]
        direction TB
        BRUT[("brut<br/>copie fidèle du CSV")]
        PROPRE[("propre<br/>types, ? → vide,<br/>doublons, période")]
        ETOILE[("etoile<br/>schéma en étoile")]
        MAKI[("makigami<br/>vues SQL : cases,<br/>retours, ping-pong")]
        ALERTE[("alerte<br/>score de risque<br/>+ raisons")]
        JUMEAU[("jumeau<br/>résultats des<br/>scénarios")]
        BRUT --> PROPRE --> ETOILE --> MAKI
    end

    subgraph PY["Python (analyses)"]
        direction TB
        PM["PM4Py<br/>contrôle de la carte"]
        SK["scikit-learn<br/>alerte précoce"]
        SIM["SimPy<br/>jumeau numérique"]
    end

    PBI["Power BI Desktop<br/>4 pages, mesures DAX<br/>(format .pbip)"]
    CI["GitHub Actions<br/>tests à chaque envoi"]

    UCI --> DL --> BRUT
    ETOILE --> PM
    MAKI -. "comparaison<br/>des comptes" .-> PM
    ETOILE --> SK --> ALERTE
    ETOILE --> SIM --> JUMEAU
    ETOILE & MAKI & ALERTE & JUMEAU --> PBI
    CI -. "rejoue chargement<br/>et tests" .-> PG
```

Sur GitHub, ce schéma s'affiche comme un dessin (format Mermaid).

## 2. Les couches de la base

Une couche est un **schéma** PostgreSQL, c'est-à-dire un dossier de tables.
Chaque couche ne lit que la couche d'avant. Si un chiffre est faux, on remonte
les couches une par une pour trouver où l'erreur est née.

| Couche | Contenu | Qui l'écrit |
|---|---|---|
| `brut` | Le CSV copié tel quel, tout en texte. On n'y touche jamais | Python (chargement) |
| `propre` | Bons types de colonnes, `?` remplacé par une valeur vide, doublons et état `-100` retirés, période du 29/02 au 31/05/2016 | SQL |
| `etoile` | Le **schéma en étoile** (détail à l'étape 6) : des tables de **faits**, une ligne par événement, par séjour dans une case du Makigami ou par incident ; et des **dimensions**, les tables de description : équipe, état, priorité, catégorie, canal, date | SQL |
| `makigami` | Des vues SQL : temps écoulé par case (équipe × état), passages entre équipes, retours en arrière, indice ping-pong | SQL |
| `alerte` | Pour chaque ticket encore ouvert 1 h après son ouverture : le risque, les 3 raisons principales, et le score de la règle simple | Python (scikit-learn) |
| `jumeau` | Pour chaque scénario et chaque simulation : délai médian, taux de SLA et carte Makigami simulée | Python (SimPy) |

**Un schéma en étoile**, c'est une table centrale de faits (ce qui s'est passé,
avec des chiffres), entourée de dimensions (qui, quoi, quand). C'est la forme
que Power BI préfère : les filtres sont simples et les calculs sont rapides.

## 3. Le rôle de chaque outil

| Outil | Rôle dans le projet | Pourquoi lui |
|---|---|---|
| **PostgreSQL** | Garde toutes les données et fait le nettoyage, le schéma en étoile et la carte Makigami en **SQL** | Gratuit et très utilisé en entreprise. L'offre demande du SQL, et un calcul en SQL se relit et se teste |
| **Python** (pandas, psycopg) | Télécharge, charge le CSV dans `brut`, lance le SQL dans l'ordre, et fait tourner les analyses | Le langage standard de la data, et il relie tous les outils |
| **pytest** | Tests automatiques : qualité des données (pas de doublon, dates dans l'ordre, sens de `made_sla`…) et justesse des calculs | Un test qui échoue arrête tout avant qu'un chiffre faux n'arrive dans Power BI |
| **PM4Py** | Recalcule, par une autre méthode, les passages d'une étape à l'autre, puis compare avec le SQL. Cible : 100 % identiques | Bibliothèque de référence en *process mining*. C'est notre **double vérification**, pas notre moteur de calcul |
| **scikit-learn** | Entraîne le modèle d'alerte et le compare à la règle simple | Standard, gratuit, et il donne des modèles qu'on peut expliquer |
| **SimPy** | Le jumeau : des tickets virtuels arrivent, attendent, passent d'équipe en équipe, se résolvent | Bibliothèque Python de **simulation à événements discrets**, adaptée aux files d'attente |
| **Power BI Desktop** | 4 pages : direction, Makigami, tickets à risque, simulateur. Les mesures DAX calculent les totaux, les taux et les médianes | Demandé par l'offre. Gratuit sur Windows |
| **Power Query** | Seulement choisir les tables et les types de colonnes | Les transformations restent en SQL, où elles sont testées. Sinon, on aurait deux vérités |
| **MCP Power BI Authoring** (Microsoft) | Me permet de créer les relations et les mesures DAX dans ton modèle, depuis le terminal | Serveur officiel, local, licence MIT. On sauvegarde le modèle avant chaque usage. Il ne crée pas les pages : tu les feras avec mes instructions |
| **Docker** | Lance PostgreSQL dans une « boîte » qui marche pareil sur tous les PC | Une commande pour démarrer, et rien à installer à la main |
| **GitHub Actions** | À chaque `git push`, télécharge les données (zip de 2,4 Mo), recharge une base vide et lance tous les tests | Prouve que le projet se reconstruit depuis zéro, pas seulement sur ton PC |
| **GitHub Projects** | La liste des tâches (étape 5) | Gratuit, et visible par un recruteur |

## 4. Les choix à savoir défendre

**Pourquoi le simulateur ne tourne pas en direct dans Power BI.** Power BI ne
sait pas lancer SimPy pendant une démo. On **calcule à l'avance** tous les
scénarios : la situation actuelle, plus 3 actions × 3 niveaux d'efficacité, soit
**10 scénarios**, avec au moins 100 simulations chacun. Dans Power BI, choisir
une action filtre simplement ces résultats : la carte, le SLA et le délai
changent tout de suite, et on voit une fourchette, pas un seul chiffre.

**Pourquoi le mode Import dans Power BI**, et pas la lecture en direct
(DirectQuery). Les données sont petites : 24 644 incidents. En mode Import,
toutes les fonctions DAX sont disponibles, le rapport est rapide, et la vidéo
de démo marche même sans base lancée.

**Pourquoi PM4Py en contrôle seulement.** Si le SQL et PM4Py, deux méthodes
écrites par des personnes différentes, donnent les mêmes passages, une erreur de
notre côté devient très peu probable. C'est la même idée qu'un double contrôle
en comptabilité.

**Pourquoi PostgreSQL 17 et pas la toute dernière version.** C'est une version
stable, maintenue plusieurs années. Une version plus ancienne a aussi moins de
risques d'incompatibilité avec le connecteur de Power BI. On le vérifiera à
l'étape 10.

## 5. Les secrets

- Le mot de passe de la base est dans `.env`, sur ton PC. Python le lit avec
  `python-dotenv`, et Docker le lit aussi.
- Dans Power BI, tu tapes le mot de passe dans la fenêtre de connexion. Power BI
  le garde sur ton PC, **pas** dans les fichiers `.pbip` envoyés sur GitHub.
- GitHub Actions utilise une base jetable, avec un mot de passe de test qui ne
  protège rien.

## 6. Les risques techniques repérés

| Risque | Ce qu'on fera |
|---|---|
| Le connecteur PostgreSQL de Power BI demande un composant en plus (pilote Npgsql), selon la version | tester à l'étape 10 ; sinon, exporter les tables en fichiers Parquet, que Power BI lit sans pilote |
| Le serveur MCP demande d'accepter ses conditions (EULA), et ce qu'il lit est envoyé au modèle d'IA | tu acceptes toi-même les conditions ; les données sont publiques et anonymes, donc rien de sensible ne part |
| La simulation est trop lente avec 10 scénarios × 100 simulations | mesurer le temps à l'étape 9, et réduire si besoin, en le disant |
| Docker Desktop n'est pas lancé (c'était le cas le 2026-12-25) | le démarrer avant l'étape 6 |

Versions vérifiées le 2026-12-25 : elles s'installent avec Python 3.13.
pm4py 2.7.23.18, simpy 4.1.2, scikit-learn 1.10.0, psycopg 3.3.11,
SQLAlchemy 2.1.10, pytest 9.2.0, python-dotenv 1.2.4.

# Étape 2 : la faisabilité

Tous les chiffres de cette page sont calculés par
[`src/faisabilite.py`](../src/faisabilite.py) et enregistrés dans
[`docs/resultats/02_faisabilite.json`](resultats/02_faisabilite.json).
Pour les recalculer :

```
python src/telecharger_donnees.py
python src/faisabilite.py
```

## 1. La source et la licence

| | |
|---|---|
| Jeu de données | *Incident management process enriched event log*, UCI Machine Learning Repository, n° 498 |
| Auteurs | Claudio Amaral, Marcelo Fantinato, Sarajane Peres (2018) |
| DOI | [10.24432/C57S4H](https://doi.org/10.24432/C57S4H) |
| Licence | **CC BY 4.0** : on peut partager et modifier les données pour tout usage, à condition de citer les auteurs |
| Origine | Le système d'audit de ServiceNow, utilisé par une entreprise informatique. Les données ont été rendues anonymes |
| Fichier | `incident_event_log.csv`, 46,2 Mo, dans un zip dont l'empreinte SHA-256 est vérifiée à chaque téléchargement |

Lu sur la page officielle le 2026-12-24. Les données restent hors de GitHub :
le script les télécharge, et l'empreinte prouve que c'est le même fichier.

## 2. Ce que contient le fichier

- **141 712 lignes, 36 colonnes, 24 918 incidents** : c'est conforme à la page officielle.
- Une ligne correspond à **une mise à jour** d'un incident. Il y a de 2 à 58 lignes
  par incident, 5 en médiane.
- Les noms sont remplacés par des codes (« Caller 2403 », « Group 56 »,
  « code 6 »). On ne connaît donc pas le vrai nom des équipes ni des catégories.
- Le texte des tickets (la description du problème) a été retiré.

## 3. Les dates

| Contrôle | Résultat |
|---|---|
| Ouvertures | du 29/02/2016 au 16/02/2017 |
| Concentration | **98,9 %** des incidents sont ouverts entre le 29/02 et le 31/05/2016. Ensuite, il n'y a plus que 5 à 94 ouvertures par mois |
| Ordre logique | 0 incident résolu avant son ouverture, 0 fermé avant sa résolution |
| Résolution → fermeture | médiane **5,02 jours**, et au moins 5,0 jours pour 90 % des incidents. C'est sans doute une fermeture automatique 5 jours après la résolution (hypothèse) |
| Jours de la semaine | 4,8 % des ouvertures le week-end, et un pic le lundi |
| Précision | à la minute près. 14 118 événements ont la même minute qu'un autre événement du même incident : on les départage avec le compteur `sys_mod_count` (règle complète à l'[étape 6](06_donnees.md)) |

**Conséquence :** on travaillera sur la période du **29/02 au 31/05/2016**. Le
délai utile est **ouverture → résolution** (`resolved_at`), et non ouverture →
fermeture : la fermeture ajoute environ 5 jours d'attente automatique.

## 4. Les valeurs manquantes

Dans ce fichier, une valeur manquante est écrite `?`. La page officielle dit
« pas de valeurs manquantes », mais aussi que `?` signifie « information
inconnue ». On les traite donc bien comme des valeurs manquantes.

| Colonne | Lignes sans valeur | Ce qu'on en fait |
|---|---|---|
| `caused_by`, `vendor`, `cmdb_ci`, `rfc`, `problem_id` | de 98 % à 100 % | inutilisables, écartées |
| `sys_created_at`, `sys_created_by` | 37,5 % | écartées : `opened_at` est toujours rempli |
| `u_symptom` | 23,3 % | gardée, avec une valeur « inconnu » |
| `assigned_to` | 19,4 % | sert seulement à repérer les changements de groupe : **aucune analyse par personne** |
| `assignment_group` | 10,0 % | indispensable pour la carte : une ligne sans groupe garde le groupe précédent (à décider à l'étape 6) |
| `resolved_at` | 2,2 % des lignes, soit **1 556 incidents** | corrigé à l'[étape 7](07_makigami.md) : la date est reprise de la dernière ligne « Résolu » pour 1 543 incidents de la période ; seuls 3 restent sans résolution |
| autres colonnes | moins de 3,5 % | gardées |

## 5. Les doublons

- **0** ligne entièrement identique à une autre.
- **5** lignes répètent le même incident avec le même compteur de mise à jour.
  Examinées à l'étape 6 : ce ne sont **pas** des copies mais des mises à jour différentes (autre heure, autre équipe). Elles sont gardées.
- **5** lignes ont un état inconnu, `-100`, sur 2 incidents. On les signale et
  on les écarte.

## 6. Le journal est incomplet

- **37,1 %** des incidents (9 254) ont des mises à jour manquantes : le compteur
  `sys_mod_count` saute des numéros.
- **34,2 %** des incidents n'apparaissent pas dans l'état `New` sur leur première
  ligne. Ils commencent en `Active`, en `Awaiting…`, et même en `Resolved` pour
  1 819 d'entre eux. Le début de leur parcours n'est pas enregistré.
- Tous les incidents finissent en `Closed`. Le fichier ne contient donc **que
  des incidents fermés**.

**Conséquence pour la carte Makigami :** elle montrera les passages
**observés**. Le nombre réel de passages entre équipes peut être plus élevé. On
comparera nos comptes à la colonne `reassignment_count`, calculée par
ServiceNow.

## 7. Le sens de `made_sla` : la preuve

La page officielle dit : *« boolean attribute that shows whether the incident
**exceeded** the target SLA »*. Si c'était vrai, `true` voudrait dire « SLA
dépassé ». Les données disent l'inverse.

**Preuve 1 : les délais.** Délai médian entre ouverture et résolution, pour les
incidents qui ont une date de résolution :

| Priorité | `made_sla = true` | `made_sla = false` |
|---|---|---|
| 1 - Critical | 2,7 h (5 incidents) | 89,5 h (265 incidents) |
| 2 - High | 0,7 h (2 incidents) | 40,8 h (406 incidents) |
| 3 - Moderate | 1,1 h (13 874 incidents) | 212,9 h (8 136 incidents) |
| 4 - Low | 1,0 h (551 incidents) | 529,2 h (123 incidents) |

Pour chaque priorité, les tickets `false` sont beaucoup plus lents. Un ticket
« SLA dépassé » ne peut pas être résolu plus vite qu'un ticket « SLA
respecté ». Donc **`false` = SLA dépassé** et **`true` = SLA respecté**.

**Preuve 2 : le parcours.** Pour 15 803 incidents, la valeur reste `true` du
début à la fin. Pour 9 114, elle passe de `true` à `false` une seule fois, sans
retour. Un seul incident est `false` dès le début. La valeur par défaut est donc
`true` (« rien n'est dépassé pour l'instant »), ce qui ne colle pas avec le sens
« SLA dépassé ».

**Résultat :** **9 115 incidents sur 24 918 (36,6 %) ont dépassé leur SLA.**

**Découverte importante :** la valeur `false` est écrite sur la **ligne de
fermeture** (9 113 incidents sur 9 115), après la résolution dans 97,9 % des
cas. Le journal ne dit donc **pas quand** le SLA a été dépassé. Il donne
seulement le verdict final.

**Conséquence pour l'alerte précoce (étape 8) :**
- la cible à prédire sera la valeur **finale** de `made_sla` ;
- la valeur de `made_sla` avant la fermeture ne doit **jamais** servir
  d'information au modèle : elle vaut presque toujours `true` jusqu'à la
  fermeture, et elle ne dit rien du risque.

**Point à surveiller :** presque tous les incidents critiques (265 sur 270) et
hauts (406 sur 408) ont dépassé leur SLA. C'est possible si leurs délais promis
sont très courts, mais on ne peut pas le vérifier, et leur petit nombre donnera
des fourchettes larges.

## 8. Ce que les données ne permettent PAS de savoir

1. **Le temps travaillé.** On a l'heure des mises à jour, pas le temps passé sur
   le ticket. On parle toujours de **temps écoulé**.
2. **Le délai promis (la cible SLA) de chaque priorité.** Il n'est pas dans le
   fichier. On ne peut pas recalculer le SLA : on utilise le verdict de ServiceNow.
3. **Le moment du dépassement du SLA.** Le verdict n'est écrit qu'à la fermeture.
4. **Les règles de pause du SLA.** On ne sait pas si l'horloge s'arrête pendant
   les états `Awaiting…` (en attente de l'utilisateur, d'un fournisseur…).
5. **La taille et les horaires réels des équipes.** On voit des codes de
   personnes, mais une personne vue dans le journal n'est pas une personne à
   temps plein. Ce seront des hypothèses du jumeau, testées en les faisant varier.
6. **Le fuseau horaire.** Les heures sont cohérentes avec des journées de
   bureau (pic de 8 h à 17 h), mais le fuseau n'est pas indiqué.
7. **Le contenu des tickets.** Le texte a été retiré, et les catégories et les
   groupes sont codés.
8. **Le parcours complet de chaque ticket** : il manque des mises à jour pour
   37,1 % des incidents.
9. **Les tickets jamais fermés.** Le fichier ne contient que des incidents
   fermés, ce qui peut rendre la situation plus belle qu'elle ne l'était.
10. **La représentativité.** C'est une seule entreprise, sur 3 mois de 2016, et
    seulement des incidents (ni demandes ni changements).

## 9. Verdict par brique

| Brique | Faisable ? | Condition |
|---|---|---|
| Carte Makigami | **Oui** | parler de passages « observés » et comparer à `reassignment_count` |
| Alerte précoce | **Oui** | cible = `made_sla` final, et aucune information connue seulement à la fermeture |
| Jumeau numérique | **Oui, avec prudence** | régler sur mars-avril 2016, vérifier sur mai 2016, et toujours afficher une fourchette |
| Version 2 (BPI Challenge 2014) | **Pas maintenant** | licence à lire seulement quand la version 1 fonctionnera |

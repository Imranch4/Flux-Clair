# Carte Makigami calculée (étape 7)

Généré par `src/exporter_makigami.py`. Lignes : les 10 équipes qui cumulent le plus de temps écoulé. `*` = moins de 30 incidents dans la case. `·` = case vide.

## Part du temps écoulé avant résolution (%)

| Équipe | Nouveau | En cours | Attente utilisateur | Attente fournisseur | Attente problème | Attente preuve | Résolu |
|---|---:|---:|---:|---:|---:|---:|---:|
| Équipe 9 | 6,1 | 5,6 | 0,2 * | 4,2 | 0,0 * | 0,0 * | 0,0 |
| Équipe 70 | 2,2 | 2,8 | 5,5 | 0,0 * | 0,0 * | 0,0 * | 0,6 |
| Équipe 20 | 1,7 | 3,6 | 0,6 | 0,0 * | 0,0 * | 0,0 * | 0,1 |
| Équipe 25 | 1,9 | 1,8 | 0,8 | 0,6 | 0,0 * | · | 0,1 |
| Équipe 10 | 0,9 | 2,1 | 1,8 | 0,1 * | 0,3 * | 0,0 * | 0,0 |
| Équipe 66 | 0,4 | 0,4 | 3,7 | · | · | · | 0,0 |
| Équipe 31 | 0,1 | 1,5 | 1,9 | 0,0 * | 0,2 * | · | 0,0 |
| Équipe 3 | 1,8 | 1,5 | 0,3 * | · | · | · | 0,0 |
| Équipe 72 | 0,9 | 2,0 | 0,2 | 0,1 * | 0,0 * | · | 0,0 |
| Équipe 15 | 1,9 | 0,6 | 0,1 * | · | 0,1 * | · | 0,0 |
| Autres équipes | 7,2 | 11,9 | 14,2 | 1,4 | 1,5 | 0,2 * | 0,3 |
| Sans équipe | 0,8 | 0,3 | 0,4 | · | · | · | 0,2 |

## Durée médiane d'un passage dans la case (heures écoulées)

| Équipe | Nouveau | En cours | Attente utilisateur | Attente fournisseur | Attente problème | Attente preuve | Résolu |
|---|---:|---:|---:|---:|---:|---:|---:|
| Équipe 9 | 119,7 | 768,6 | 189,0 * | 1 384,8 | 22,6 * | 167,5 * | 0,0 |
| Équipe 70 | 0,4 | 0,6 | 70,6 | 92,5 * | 54,9 * | 43,5 * | 0,0 |
| Équipe 20 | 2,0 | 23,4 | 21,9 | 20,3 * | 83,6 * | 100,0 * | 0,0 |
| Équipe 25 | 24,4 | 21,3 | 68,5 | 621,6 | 97,7 * | · | 0,0 |
| Équipe 10 | 22,2 | 32,3 | 218,1 | 728,4 * | 1 173,6 * | 406,0 * | 0,0 |
| Équipe 66 | 2,9 | 1,7 | 214,2 | · | · | · | 0,0 |
| Équipe 31 | 4,5 | 18,1 | 214,0 | 599,7 * | 384,4 * | · | 0,0 |
| Équipe 3 | 86,6 | 99,8 | 174,4 * | · | · | · | 0,0 |
| Équipe 72 | 15,6 | 152,0 | 70,7 | 1 592,9 * | 193,5 * | · | 0,0 |
| Équipe 15 | 41,8 | 19,7 | 159,9 * | · | 5 353,0 * | · | 0,0 |
| Autres équipes | 2,0 | 2,6 | 39,0 | 201,0 | 69,0 | 665,5 * | 0,0 |
| Sans équipe | 18,6 | 3,4 | 136,9 | · | · | · | 0,0 |

## Nombre d'incidents passés par la case

| Équipe | Nouveau | En cours | Attente utilisateur | Attente fournisseur | Attente problème | Attente preuve | Résolu |
|---|---:|---:|---:|---:|---:|---:|---:|
| Équipe 9 | 365 | 198 | 20 * | 106 | 1 * | 4 * | 85 |
| Équipe 70 | 8 408 | 6 830 | 2 107 | 14 * | 21 * | 1 * | 10 979 |
| Équipe 20 | 1 749 | 1 200 | 183 | 3 * | 6 * | 1 * | 450 |
| Équipe 25 | 1 167 | 1 106 | 317 | 62 | 15 * | · | 1 285 |
| Équipe 10 | 333 | 353 | 161 | 6 * | 11 * | 1 * | 339 |
| Équipe 66 | 425 | 272 | 251 | · | · | · | 378 |
| Équipe 31 | 145 | 193 | 99 | 2 * | 5 * | · | 194 |
| Équipe 3 | 123 | 53 | 10 * | · | · | · | 98 |
| Équipe 72 | 405 | 262 | 41 | 2 * | 3 * | · | 372 |
| Équipe 15 | 71 | 43 | 9 * | · | 1 * | · | 48 |
| Autres équipes | 8 289 | 7 813 | 2 891 | 134 | 199 | 7 * | 10 114 |
| Sans équipe | 603 | 315 | 122 | · | · | · | 385 |

## Flèches entre les cases

| Type | Nombre |
|---|---:|
| Changement d'étape | 36 231 |
| Passage à une autre équipe | 13 928 |
| Retour vers une équipe déjà vue | 4 927 |
| Première affectation | 533 |
| Réouverture | 313 |

## Indicateurs

| Code | Indicateur | Valeur | Unité |
|---|---|---:|---|
| I1 | Taux de respect du SLA | 63,40 | % |
| I2a | Délai de résolution, médiane | 15,75 | h |
| I2b | Délai de résolution, 90e centile | 359,68 | h |
| I2c | Incidents dont la date de résolution est reprise de la dernière ligne « Résolu » | 1 543 | incidents |
| I2d | Incidents fermés sans aucune résolution (exclus de I2) | 3 | incidents |
| I3 | Incidents par semaine complète, moyenne | 1 844 | incidents/semaine |
| I4a | Passages entre équipes par incident, moyenne | 0,765 | passages |
| I4b | Incidents avec 2 passages entre équipes ou plus | 17,07 | % |
| I5a | Incidents avec un retour en arrière (équipe déjà vue ou réouverture) | 11,26 | % |
| I5b | Incidents avec un retour vers une équipe déjà vue | 10,53 | % |
| I6 | Incidents traités par une seule équipe | 61,09 | % |
| I8 | Part du temps écoulé avant résolution passée en attente | 38,57 | % |

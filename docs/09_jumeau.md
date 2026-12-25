# Étape 9 : le jumeau numérique

**Question :** peut-on tester une action Lean sur ordinateur, avant de la faire en
vrai, et estimer son effet sur le délai et le SLA ?

**Réponse courte :** oui, avec deux limites à dire tout de suite.
- **Le protocole écrit à l'étape 3 échoue.** Réglé sur mars-avril, le jumeau
  prévoit pour mai un délai médian de 22 h, alors que le vrai est de 2 h. Mars est
  trop différent du reste.
- **La variante réglée sur avril seul reproduit mai**, avec 13 % d'écart sur le
  délai médian (cible : 15 % au plus). Les résultats ci-dessous sont des
  **estimations sous hypothèses**, toujours en fourchette, jamais des promesses.

Code : [`src/jumeau.py`](../src/jumeau.py). Résultats complets :
[`resultats/09_jumeau.json`](resultats/09_jumeau.json). Pour relancer (quelques
minutes, 100 simulations par cas) :

```
python src/construire_base.py
python src/jumeau.py
```

## 1. Comment marche le jumeau

C'est une **simulation à événements discrets** écrite avec SimPy. Elle rejoue le
service ticket par ticket.

1. **Les arrivées sont les vraies.** Chaque ticket de mai 2016 arrive à sa vraie
   heure d'ouverture, avec sa vraie priorité. Le jumeau ne prédit pas le volume :
   il prédit ce que devient le flux.
2. **Le parcours vient d'un ticket réel comparable.** Pour chaque ticket qui arrive,
   le jumeau tire au hasard un ticket de la période de réglage qui lui ressemble :
   **même priorité à l'ouverture, même première équipe** (ligne de la carte
   Makigami) et **même créneau d'ouverture** (nuit, matin, début d'après-midi, fin
   de journée, soir, week-end). Il copie son parcours : la suite des passages
   (équipe, étape, temps écoulé). S'il y a moins de 30 tickets comparables, il
   élargit le groupe (priorité et créneau, puis priorité seule).
3. **Le verdict SLA est recalculé.** Le délai promis n'est pas dans les données. Le
   jumeau apprend, pour chaque priorité, le seuil de délai qui reproduit le mieux le
   verdict `made_sla` de la période de réglage. Un ticket simulé respecte le SLA si
   son délai est inférieur ou égal à ce seuil.
4. **Une période de chauffe.** Le jumeau démarre vide, alors que le vrai service
   avait déjà des tickets en cours. On rejoue donc aussi les tickets ouverts du 17
   au 30 avril, sans les mesurer.
5. **100 simulations par cas.** Chaque simulation tire d'autres tickets
   comparables. On publie le 5ᵉ, le 50ᵉ et le 95ᵉ centile des résultats : la
   fourchette.

**Contrôle du moteur :** si l'on rejoue les vrais parcours de mai au lieu d'en tirer,
le jumeau retrouve exactement le vrai délai médian de mai (2,025 h). Pour que ce
soit vrai, deux corrections ont été nécessaires :
- **le début non enregistré.** Le temps entre l'ouverture et la première mise à
  jour enregistrée n'est dans aucune case de la carte. Le jumeau le garde en tête
  du parcours, mais hors de la carte, comme dans la réalité ;
- **la mise à jour datée avant l'ouverture.** Pour 1 105 tickets, la première mise
  à jour est datée avant l'ouverture : on retire ce surplus au début du parcours.

## 2. Les hypothèses, et ce qui change si elles sont fausses

On ne connaît **ni les horaires ni la taille des équipes**. Chaque hypothèse est
écrite ici, et, chaque fois que c'est possible, testée en la changeant (sections 3
et 4).

| # | Hypothèse | Pourquoi | Si elle est fausse |
|---|---|---|---|
| H1 | Les arrivées ne changent pas avec l'action | on teste le traitement, pas la demande | non mesuré : une check-list pourrait aussi éviter des réouvertures |
| H2 | Un ticket se comporte comme un ticket réel **de même priorité, même première équipe, même créneau** | c'est l'information connue à l'arrivée | sans la première équipe, l'écart sur le délai médian de mai passe de **13 % à 27 %** |
| H3 | **Horaires :** leur effet passe par le créneau d'ouverture (un ticket ouvert à 17 h attend la nuit) | les horaires réels sont inconnus | sans le créneau, l'écart passe de **13 % à 43 %** : c'est l'hypothèse qui pèse le plus |
| H4 | **Taille des équipes :** le temps d'une case ne dépend pas de la charge de l'équipe (gamma = 0) | en avril, le lien observé est quasi nul : gamma = 0,02 | avec une forte dépendance (gamma = 0,5), la vérification tient (9 % d'écart) et les gains de l'action A grandissent (section 4) |
| H5 | **Verdict SLA :** respecté si délai ≤ seuil de la priorité | le délai promis n'est pas dans les données | appliqué aux **vrais** délais de mai, ce seuil donne le bon verdict pour **98,1 %** des tickets, et un taux de 77,48 % au lieu de 77,52 % |
| H6 | **Effet des actions :** celui décrit à la section 4, sur 25, 50 ou 75 % des tickets concernés | on ne sait pas combien de tickets l'action corrigerait | c'est pour cela que chaque action a 3 niveaux |
| H7 | La check-list (action C) ne coûte rien | hypothèse optimiste | si elle prend 15 minutes par ticket, son gain sur le délai médian disparaît au niveau 25 % (section 4) |
| H8 | Les durées sont des **temps écoulés**, 24 h sur 24 | le journal n'enregistre pas le temps travaillé | le jumeau ne dit rien de la charge de travail des personnes |

**Le lien entre charge et durée (H4).** Pour chaque grande équipe, j'ai mesuré si
ses étapes « Nouveau » et « En cours » durent plus longtemps quand elle a plus de
tickets en main. Ce lien est **quasi nul en avril** (0,02). Sur mars-avril, il vaut
0,57, mais c'est surtout la rupture de mars : beaucoup de tickets en cours et des
délais longs en même temps. C'est un lien observé, pas une preuve de cause.

**Les seuils SLA appris sur avril :**

| Priorité | Seuil appris | Verdicts d'avril reproduits |
|---|---|---|
| 1 - Critique | 0,07 h (4 min) | 97,6 % |
| 2 - Haute | 0,12 h (7 min) | 99,3 % |
| 3 - Modérée | 114,2 h | 96,8 % |
| 4 - Basse | 311,5 h | 100 % |

Les seuils très courts des priorités 1 et 2 viennent des données : en avril et en
mai, 97 à 100 % de ces tickets sont notés « SLA dépassé ». Le SLA de ces priorités
porte peut-être sur la prise en charge, pas sur la résolution. Les données ne
permettent pas de le savoir. C'est une question à poser au métier.

## 3. La vérification sur mai (indicateur I10)

**La cible, fixée à l'étape 1 :** la vraie valeur de mai tombe dans la fourchette
simulée, et l'écart sur le délai médian ne dépasse pas 15 %.

**La règle de choix, fixée avant les résultats :** le simulateur utilise le réglage
qui a le plus petit écart sur le délai médian de mai.

| Mai 2016 | Réel | Réglé sur mars-avril (protocole écrit) | Réglé sur avril (variante annoncée) |
|---|---|---|---|
| Délai médian | **2,03 h** | 22,05 h [20,46 ; 23,27] → **écart 989 %** ❌ | 2,29 h [2,02 ; 2,70] → **écart 13,2 %** ✅ dans la fourchette ✅ |
| 90ᵉ centile du délai | **291,1 h** | 362,4 h [357,7 ; 379,7] → écart 24 % | 258,7 h [237,0 ; 272,2] → écart 11 %, hors fourchette |
| Taux de respect du SLA | **77,5 %** | 66,3 % [65,7 ; 67,0] | 78,3 % [77,8 ; 79,1] → 0,8 point de trop, juste hors fourchette |

*Entre crochets : la fourchette du 5ᵉ au 95ᵉ centile sur 100 simulations.*

**Le verdict :**
- **Le protocole écrit échoue nettement.** Les parcours de mars sont beaucoup plus
  longs : le jumeau « importe » mars dans mai. Je le garde publié, parce qu'il montre
  qu'un jumeau réglé sur une période qui ne ressemble plus au présent se trompe
  d'un facteur 10.
- **La variante sur avril atteint la cible sur le délai médian.** Le taux de SLA est
  très proche (0,8 point), mais juste en dehors de la fourchette. Cette fourchette
  ne mesure que le hasard des tirages : elle est donc étroite.
- **Le jumeau est trop optimiste sur les tickets les plus longs** : son 90ᵉ centile
  est 11 % trop bas. Les gains sur les tickets longs sont donc à lire avec plus de
  prudence que les gains sur le délai médian.
- **Attention :** cette variante a été ajoutée **après** avoir vu la rupture de mars.
  C'est écrit ici, et le résultat du protocole n'est pas caché.

**Sensibilité aux hypothèses (réglage avril, délai médian de mai) :**

| Variante | Délai médian simulé | Écart |
|---|---|---|
| Base (H2, H3, H4 comme ci-dessus) | 2,29 h | 13,2 % |
| Sans le créneau d'ouverture (H3 fausse) | 2,89 h | 42,6 % |
| Sans la première équipe (H2 réduite) | 2,58 h | 27,4 % |
| Dépendance à la charge observée (gamma = 0,02) | 2,29 h | 13,2 % |
| Forte dépendance à la charge (gamma = 0,5) | 2,22 h | 9,4 % |

## 4. Les 3 actions Lean testées

Toutes sont appliquées aux tickets de mai, avec **les mêmes tirages** que la
référence : la différence vient seulement de l'action.

| Action | Ce que le jumeau change | Tickets concernés (avril) |
|---|---|---|
| **A. Bonne équipe dès l'ouverture** | seule l'équipe qui a résolu le ticket garde ses passages ; ceux des autres équipes disparaissent | 32,6 % (plusieurs équipes) |
| **B. Fin du ping-pong** | les détours A → B → A sont supprimés : le ticket reste chez A | 9,2 % (un retour d'équipe) |
| **C. Check-list à l'ouverture** | les passages « Attente utilisateur » disparaissent | 17,9 % (une attente utilisateur) |

**Résultats (hypothèses de base, réglage avril, 100 simulations par cas).** Gain par
rapport à la référence, médiane des simulations et fourchette du 5ᵉ au 95ᵉ centile :

| Scénario | Délai médian (réf. 2,29 h) | 90ᵉ centile (réf. 258,7 h) | Respect du SLA (réf. 78,3 %) |
|---|---|---|---|
| A à 25 % | −0,22 h [−0,40 ; −0,15] | −21 h | +1,0 pt [+0,8 ; +1,2] |
| A à 50 % | −0,42 h [−0,61 ; −0,33] | −38 h | +2,0 pts [+1,8 ; +2,4] |
| A à 75 % | −0,62 h [−0,83 ; −0,52] | −51 h | +3,1 pts [+2,8 ; +3,4] |
| B à 25 % | −0,03 h [−0,09 ; 0,00] | −6 h | +0,3 pt [+0,2 ; +0,4] |
| B à 50 % | −0,07 h [−0,16 ; −0,02] | −16 h | +0,6 pt [+0,5 ; +0,8] |
| B à 75 % | −0,09 h [−0,22 ; −0,03] | −22 h | +1,0 pt [+0,8 ; +1,2] |
| C à 25 % | −0,24 h [−0,42 ; −0,15] | −25 h | +1,5 pt [+1,3 ; +1,8] |
| C à 50 % | −0,45 h [−0,67 ; −0,33] | −52 h | +3,0 pts [+2,7 ; +3,3] |
| C à 75 % | −0,67 h [−0,85 ; −0,52] | −75 h | +4,5 pts [+4,1 ; +4,9] |

**Si les hypothèses sont fausses :**

| Variante | Ce qui change |
|---|---|
| Forte dépendance à la charge (gamma = 0,5) | libérer une équipe accélère aussi les autres tickets : **A à 75 % passe à +4,0 points de SLA** (au lieu de +3,1), B à 75 % à +1,4 ; C reste à +4,5 |
| La check-list prend 15 min par ticket | C à 25 % ne fait plus gagner de temps sur le délai médian : **[−0,17 h ; +0,10 h]**. Le gain de SLA reste le même (+1,5 point), parce que les seuils SLA se comptent en heures |
| Dépendance à la charge observée (0,02) | rien ne change de façon visible |

**Ce que cela veut dire pour une décision :**
- **B (fin du ping-pong) pèse peu** dans toutes les hypothèses. Peu de tickets sont
  concernés, et les détours sont souvent courts.
- **A et C ont des effets proches à efficacité égale.** C fait mieux sur le SLA et
  sur les tickets longs, parce que l'attente de l'utilisateur dure longtemps.
- **Le classement dépend de l'efficacité réelle**, que les données ne donnent pas.
  A réussie à 75 % (+3,1 points) bat C réussie à 25 % (+1,5 point). La prochaine
  étape n'est donc pas un calcul : c'est un **Gemba**, aller voir sur le terrain
  pourquoi les tickets attendent l'utilisateur ou changent d'équipe, puis un essai
  sur quelques semaines.

## 5. Les limites

- **La fourchette publiée ne mesure que le hasard des tirages.** Elle ne mesure pas
  l'erreur des hypothèses. La vraie incertitude est plus large : c'est pour cela
  qu'il y a 3 niveaux d'efficacité et des variantes d'hypothèses.
- **Les actions sont modélisées de façon optimiste** (H6). Par exemple, A suppose
  que l'équipe qui résout n'aurait pas eu besoin du travail des autres équipes.
- **Un lien n'est pas une cause.** Un ticket qui attend l'utilisateur est peut-être
  déjà un ticket difficile. Le jumeau suppose que, sans cette attente, le reste de
  son parcours ne change pas.
- **Une seule période de vérification** (mai), et un réglage sur un seul mois
  (avril).
- **Mars 2016 reste inexpliqué.** Le jumeau ne sait pas reproduire un changement de
  régime qu'il n'a jamais vu.

## 6. Ce que lit Power BI

| Table | Contenu |
|---|---|
| `jumeau.scenario` | les 10 scénarios (référence + 3 actions × 3 niveaux) |
| `jumeau.resume` | pour chaque scénario et chaque hypothèse : délai médian, 90ᵉ centile et SLA, en fourchette, et le gain par rapport à la référence |
| `jumeau.carte` | la carte Makigami simulée de mai pour chaque scénario (heures par case) : elle change quand on choisit une action |
| `jumeau.validation` | la comparaison avec la réalité de mai (I10) |
| `jumeau.simulation` | les résultats de chaque simulation |

## 7. Les tests automatiques (20 pour cette étape)

- **La logique :** chaque action fait ce qui est écrit, aucune action n'ajoute de
  temps, le seuil SLA retrouve une règle connue, et SimPy rend exactement la somme
  des durées. Avec une charge, il allonge bien les étapes de l'équipe.
- **Les résultats :** 10 scénarios, toutes les simulations présentes, tous les
  tickets de mai mesurés, la réalité de mai recalculée en SQL, aucune action qui
  dégrade une simulation, un gain qui grandit avec l'efficacité, des fourchettes
  dans l'ordre, une carte qui fait 100 % et la check-list qui retire bien 75 % de
  l'attente utilisateur au niveau 75 %.
- **Le résultat publié** vient d'un calcul sur au moins 100 simulations, et le
  réglage retenu respecte la règle de choix.

Des erreurs mises exprès dans le code (une check-list qui ajoute du temps, un
moteur qui oublie la dernière étape) font bien échouer 4 tests.

GitHub Actions fait tourner le jumeau en **mode rapide** (10 simulations par cas) :
cela vérifie que tout se reconstruit et reste cohérent. Les chiffres publiés
viennent du calcul complet, qui est reproductible : relancé, il redonne
exactement le même fichier de résultats.

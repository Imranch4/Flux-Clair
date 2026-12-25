"""Tests de l'alerte précoce (étape 8) : surtout, AUCUNE fuite d'information.

Une fuite, c'est donner au modèle une information connue seulement après l'instant T
(ouverture + 1 h). Le modèle aurait alors l'air bon sur le papier et serait inutile en vrai.
"""

import json

from alerte import VARIABLES
from config import RACINE

INTERDITES = {"made_sla", "sla_respecte", "cible", "cible_depasse", "resolved_at", "resolu_le",
              "resolu_le_effectif", "closed_at", "ferme_le", "closed_code", "code_cloture",
              "resolved_by", "knowledge", "delai_resolution_h", "reassignment_count_final",
              "reopen_count_final", "nb_evenements", "nb_maj_absentes", "journal_complet",
              "derniere_maj_utilisee", "periode", "incident", "ouvert_le", "instant_t", "score_regle"}


def test_le_modele_ne_voit_aucune_colonne_interdite():
    assert not set(VARIABLES) & INTERDITES


def test_aucune_mise_a_jour_apres_t(valeur):
    assert valeur("SELECT count(*) FROM alerte.situation_t WHERE derniere_maj_utilisee > instant_t") == 0


def test_tous_les_tickets_sont_encore_ouverts_a_t(valeur):
    assert valeur("SELECT count(*) FROM alerte.situation_t") == 15_645
    assert valeur("""SELECT count(*) FROM alerte.situation_t s JOIN etoile.fait_incident i USING (incident)
                     WHERE coalesce(i.resolu_le_effectif, i.ferme_le) <= s.instant_t""") == 0


def test_le_nombre_de_mises_a_jour_a_t_est_recalcule_a_l_identique(valeur):
    # Recalcul indépendant depuis le schéma en étoile : seulement les lignes datées <= T.
    assert valeur("""SELECT count(*) FROM alerte.situation_t s
                     LEFT JOIN (SELECT s2.incident, count(e.*) AS n
                                FROM alerte.situation_t s2
                                JOIN etoile.fait_evenement e
                                  ON e.incident = s2.incident AND e.horodatage <= s2.instant_t
                                GROUP BY s2.incident) r USING (incident)
                     WHERE s.nb_maj_a_t <> coalesce(r.n, 0)""") == 0


def test_la_charge_ne_compte_que_le_passe(valeur):
    # La charge à T est recalculée : ouverts avant T moins résolus (ou fermés) avant T.
    assert valeur("""SELECT count(*) FROM (SELECT * FROM alerte.situation_t ORDER BY incident LIMIT 200) s
                     WHERE s.charge_service_a_t <>
                           (SELECT count(*) FILTER (WHERE i.ouvert_le <= s.instant_t)
                                 - count(*) FILTER (WHERE coalesce(i.resolu_le_effectif, i.ferme_le) <= s.instant_t)
                            FROM etoile.fait_incident i)""") == 0


def test_la_regle_simple_est_celle_de_l_etape_3(valeur):
    assert valeur("""SELECT count(*) FROM alerte.situation_t
                     WHERE score_regle <> (coalesce(priorite_a_t IN (1, 2), false))::int
                                        + (nb_equipes_a_t >= 2)::int
                                        + (coalesce(en_attente_utilisateur_a_t, false))::int""") == 0


def test_scores_ecrits_pour_mai(valeur):
    assert valeur("SELECT count(*) FROM alerte.score") == 4_105
    assert valeur("SELECT count(*) FROM alerte.score WHERE risque < 0 OR risque > 1") == 0
    assert valeur("SELECT count(*) FROM alerte.score WHERE ouvert_le < '2016-05-01'") == 0
    assert valeur("SELECT count(*) FROM alerte.score WHERE dans_les_20_pct") == 821


def test_verdict_ecrit_et_coherent():
    r = json.loads((RACINE / "docs" / "resultats" / "08_alerte.json").read_text(encoding="utf-8"))
    bas = r["bootstrap_modele_moins_regle"]["ecart_precision_moyenne_ic95"][0]
    assert (bas > 0) == r["verdict"].startswith("le modèle fait mieux")

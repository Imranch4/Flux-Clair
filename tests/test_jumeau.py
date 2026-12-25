"""Tests du jumeau numérique (étape 9).

D'abord la logique (sans base) : actions Lean, verdict SLA, moteur SimPy.
Ensuite les résultats écrits dans le schéma jumeau.
"""

import json

import numpy as np
import pandas as pd
import pytest

import jumeau as j

A, B, C = 70, 9, 20   # trois équipes fictives


# ---------------------------------------------------------------- Logique

def total(p):
    return sum(d for _, _, d in p)


def test_ajuster_ajoute_le_debut_non_enregistre():
    p = j.ajuster([(A, 2, 1.0)], 3.0)
    assert p[0] == (0, j.DEBUT_NON_ENREGISTRE, 2.0) and total(p) == pytest.approx(3.0)


def test_ajuster_retire_le_temps_avant_l_ouverture():
    p = j.ajuster([(A, 1, 0.5), (A, 2, 2.0)], 1.5)
    assert total(p) == pytest.approx(1.5) and p[0][2] == 0 and p[1][2] == pytest.approx(1.5)


def test_action_a_garde_seulement_l_equipe_qui_resout():
    p = [(0, 1, 1.0), (A, 1, 2.0), (B, 2, 3.0), (A, 2, 4.0), (C, 2, 5.0)]
    assert j.action_a(p) == [(0, 1, 1.0), (C, 2, 5.0)]
    assert j.action_a([(A, 1, 1.0), (A, 2, 1.0)]) == [(A, 1, 1.0), (A, 2, 1.0)]


def test_action_b_supprime_les_detours():
    assert j.action_b([(A, 1, 1.0), (B, 2, 2.0), (A, 2, 3.0)]) == [(A, 1, 1.0), (A, 2, 3.0)]
    assert j.action_b([(A, 1, 1.0), (B, 2, 2.0), (C, 2, 3.0), (B, 2, 4.0)]) == \
        [(A, 1, 1.0), (B, 2, 2.0), (B, 2, 4.0)]
    sans_retour = [(A, 1, 1.0), (B, 2, 2.0)]
    assert j.action_b(sans_retour) == sans_retour


def test_action_c_supprime_l_attente_utilisateur():
    p = [(A, 2, 1.0), (A, j.ATTENTE_UTILISATEUR, 9.0), (A, 2, 1.0)]
    assert j.action_c(p) == [(A, 2, 1.0), (A, 2, 1.0)]


def test_aucune_action_n_ajoute_du_temps():
    rng = np.random.default_rng(0)
    for _ in range(500):
        p = [(int(rng.choice([0, A, B, C])), int(rng.integers(1, 7)), float(rng.exponential(5)))
             for _ in range(rng.integers(1, 8))]
        for f in j.FONCTIONS.values():
            assert total(f(p)) <= total(p) + 1e-9


def test_seuil_optimal_retrouve_la_regle():
    d = np.arange(1, 101, dtype=float)
    seuil, accord = j.seuil_optimal(d, d <= 40)
    assert seuil == 40 and accord == 1.0


def test_creneau():
    assert j.creneau(pd.Timestamp("2016-05-07 10:00")) == "week-end"        # samedi
    assert j.creneau(pd.Timestamp("2016-05-09 16:30")).startswith("fin de journée")


def test_simpy_sans_charge_rend_la_somme_des_durees():
    parcours = [[(A, 1, 1.5), (A, 2, 2.0)], [(0, 0, 0.25), (B, 3, 4.0)], []]
    delais, heures, _ = j.simuler(parcours, np.array([0.0, 1.0, 2.0]), np.array([True, True, True]))
    assert delais.tolist() == pytest.approx([3.5, 4.25, 0.0])
    assert (0, j.DEBUT_NON_ENREGISTRE) not in heures            # hors de la carte, comme le réel


def test_simpy_la_charge_allonge_les_etapes_de_l_equipe():
    # Deux tickets en même temps chez A, charge de référence 1 : avec gamma = 1, le 2e double.
    parcours = [[(A, 2, 10.0)], [(A, 2, 10.0)]]
    delais, _, _ = j.simuler(parcours, np.array([0.0, 0.0]), np.array([True, True]), 1.0, {A: 1.0})
    assert sorted(delais.tolist()) == pytest.approx([10.0, 20.0])


# ---------------------------------------------------------------- Résultats dans la base

@pytest.fixture(scope="module")
def nb_sim(cur):
    cur.execute("SELECT valeur FROM jumeau.parametre WHERE cle = 'nb_simulations'")
    return int(cur.fetchone()[0])


def test_dix_scenarios(valeur):
    assert valeur("SELECT count(*) FROM jumeau.scenario") == 10


def test_chaque_cas_a_toutes_ses_simulations(cur, nb_sim):
    cur.execute("""SELECT reglage, hypothese, scenario_id, count(*) FROM jumeau.simulation
                   GROUP BY 1, 2, 3 HAVING count(*) <> %s""", (nb_sim,))
    assert cur.fetchall() == []


def test_le_jumeau_mesure_tous_les_tickets_de_mai(valeur):
    mai = valeur("""SELECT count(*) FROM etoile.fait_incident WHERE resolu_le_effectif IS NOT NULL
                    AND ouvert_le >= '2016-05-01' AND ouvert_le < '2016-06-01'""")
    assert valeur("SELECT min(nb_tickets) FROM jumeau.simulation") == mai
    assert valeur("SELECT max(nb_tickets) FROM jumeau.simulation") == mai


def test_la_realite_de_mai_vient_de_sql(valeur):
    mediane = valeur("""SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY delai_resolution_h)
                        FROM etoile.fait_incident WHERE resolu_le_effectif IS NOT NULL
                        AND ouvert_le >= '2016-05-01' AND ouvert_le < '2016-06-01'""")
    sla = valeur("""SELECT 100 * avg(sla_respecte::int) FROM etoile.fait_incident
                    WHERE resolu_le_effectif IS NOT NULL
                    AND ouvert_le >= '2016-05-01' AND ouvert_le < '2016-06-01'""")
    assert float(valeur("SELECT max(reel) FROM jumeau.validation WHERE indicateur = 'delai_median_h'")) \
        == pytest.approx(float(mediane), abs=1e-4)
    assert float(valeur("SELECT max(reel) FROM jumeau.validation WHERE indicateur = 'taux_sla_pct'")) \
        == pytest.approx(float(sla), abs=1e-4)


def test_une_action_ne_degrade_jamais_une_simulation(valeur):
    """Sans effet de charge, chaque ticket garde ou raccourcit son parcours : aucune
    simulation avec action ne peut être pire que la même simulation sans action."""
    assert valeur("""
        SELECT count(*) FROM jumeau.simulation a
        JOIN jumeau.simulation r ON r.reglage = a.reglage AND r.hypothese = a.hypothese
             AND r.simulation = a.simulation AND r.scenario_id = 'REF'
        WHERE a.hypothese = 'base' AND a.scenario_id <> 'REF'
          AND (a.delai_median_h > r.delai_median_h + 1e-9 OR a.taux_sla_pct < r.taux_sla_pct - 1e-9)""") == 0


def test_plus_d_efficacite_donne_plus_de_gain(valeur):
    """Les tickets touchés à 25 % le sont aussi à 50 % et à 75 % : le gain ne peut que grandir."""
    assert valeur("""
        SELECT count(*) FROM jumeau.simulation a
        JOIN jumeau.simulation b ON b.reglage = a.reglage AND b.hypothese = a.hypothese
             AND b.simulation = a.simulation
             AND left(b.scenario_id, 1) = left(a.scenario_id, 1)
             AND substr(b.scenario_id, 2)::int > substr(a.scenario_id, 2)::int
        WHERE a.hypothese = 'base' AND a.scenario_id <> 'REF'
          AND b.delai_median_h > a.delai_median_h + 1e-9""") == 0


def test_fourchettes_ordonnees(valeur):
    assert valeur("SELECT count(*) FROM jumeau.resume WHERE NOT (p5 <= p50 AND p50 <= p95)") == 0
    assert valeur("SELECT count(*) FROM jumeau.validation WHERE NOT (p5 <= p50 AND p50 <= p95)") == 0


def test_carte_de_chaque_scenario_fait_100_pct(cur):
    cur.execute("SELECT scenario_id, sum(part_du_temps_pct) FROM jumeau.carte GROUP BY 1")
    rows = cur.fetchall()
    assert len(rows) == 10
    for _, s in rows:
        assert float(s) == pytest.approx(100, abs=0.05)


def test_la_carte_simulee_a_les_memes_lignes_que_la_reelle(valeur):
    assert valeur("""SELECT count(*) FROM jumeau.carte c
                     LEFT JOIN makigami.dim_ligne d USING (ligne) WHERE d.ligne IS NULL""") == 0


def test_check_list_retire_l_attente_utilisateur_de_la_carte(valeur):
    ref = valeur("SELECT sum(heures_moyennes) FROM jumeau.carte WHERE scenario_id = 'REF' AND etat_id = 3")
    c75 = valeur("SELECT coalesce(sum(heures_moyennes), 0) FROM jumeau.carte WHERE scenario_id = 'C75' AND etat_id = 3")
    assert float(c75) == pytest.approx(0.25 * float(ref), rel=0.15)


def test_resultat_publie_sur_au_moins_100_simulations():
    """Le JSON du dépôt (celui cité dans la doc) vient d'un calcul complet, pas du mode rapide."""
    r = json.loads(j.SORTIE.read_text(encoding="utf-8"))
    assert r["nb_simulations_par_cas"] >= 100
    ecarts = {v["reglage"]: v["ecart_relatif_pct"] for v in r["validation"]
              if v["hypothese"] == "base" and v["indicateur"] == "delai_median_h"}
    assert r["reglage_retenu_pour_le_simulateur"] == min(ecarts, key=ecarts.get)

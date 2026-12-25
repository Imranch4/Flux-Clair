"""Tests de la carte Makigami (étape 7)."""

from decimal import Decimal

import pytest

# Valeurs de référence calculées à l'étape 7. Power BI devra retrouver les mêmes (étape 11).
REFERENCE = {
    "I1": Decimal("63.40"),   # respect du SLA, %
    "I2a": Decimal("15.75"),  # délai médian, h
    "I2b": Decimal("359.68"), # délai 90e centile, h
    "I2c": Decimal("1543"),   # résolution reprise de la dernière ligne « Résolu »
    "I2d": Decimal("3"),      # fermés sans aucune résolution
    "I3": Decimal("1844.0"),  # incidents par semaine complète
    "I4a": Decimal("0.765"),  # passages entre équipes par incident
    "I4b": Decimal("17.07"),  # % incidents avec 2 passages ou plus
    "I5a": Decimal("11.26"),  # % retour en arrière
    "I5b": Decimal("10.53"),  # % retour vers une équipe déjà vue
    "I6": Decimal("61.09"),   # % une seule équipe
    "I8": Decimal("38.57"),   # % du temps en attente
}


def test_indicateurs_de_reference(cur):
    cur.execute("SELECT code, valeur FROM makigami.indicateur")
    assert dict(cur.fetchall()) == REFERENCE


def test_les_cases_contiennent_tout_le_temps(valeur):
    """Fusionner les séjours en passages ne doit ni perdre ni créer de temps."""
    passages = valeur("SELECT sum(duree_h) FROM makigami.passage")
    sejours = valeur("SELECT sum(duree_avant_resolution_h) FROM etoile.fait_sejour")
    assert passages == sejours
    assert abs(valeur("SELECT sum(part_du_temps_pct) FROM makigami.case_carte") - 100) < Decimal("0.2")


def test_un_passage_change_de_case(valeur):
    # Deux passages qui se suivent ne sont jamais dans la même case (sinon ils auraient été fusionnés).
    assert valeur("""SELECT count(*) FROM (
                         SELECT equipe_id, etat_id,
                                lag(equipe_id) OVER w AS eq_avant, lag(etat_id) OVER w AS et_avant
                         FROM makigami.passage WINDOW w AS (PARTITION BY incident ORDER BY num_passage)) x
                     WHERE equipe_id = eq_avant AND etat_id = et_avant""") == 0


def test_la_carte_a_12_lignes(valeur):
    assert valeur("SELECT count(DISTINCT ligne) FROM makigami.ligne_equipe") == 12


def test_ping_pong_coherent(valeur):
    assert valeur("SELECT count(*) FROM makigami.parcours_incident") == 24_644
    assert valeur("""SELECT count(*) FROM makigami.parcours_incident
                     WHERE une_seule_equipe AND (nb_passages_equipe > 0 OR retour_equipe)""") == 0
    assert valeur("SELECT count(*) FROM makigami.parcours_incident WHERE nb_retours_equipe > nb_passages_equipe") == 0


def test_fleches_de_retour_egales_aux_retours_par_incident(valeur):
    fleches = valeur("SELECT sum(nb) FROM makigami.fleche WHERE type_fleche = 'Retour vers une équipe déjà vue'")
    assert fleches == valeur("SELECT sum(nb_retours_equipe) FROM makigami.parcours_incident")


def test_aucune_case_n_utilise_le_temps_apres_resolution(valeur):
    assert valeur("""SELECT count(*) FROM makigami.passage p JOIN etoile.fait_incident i USING (incident)
                     WHERE i.resolu_le_effectif IS NOT NULL AND p.debut >= i.resolu_le_effectif AND p.duree_h > 0""") == 0


@pytest.mark.lent
def test_pm4py_trouve_les_memes_passages_que_le_sql():
    from controle_pm4py import controler
    r = controler()
    for resultat in r["resultats"]:
        assert resultat["identique_a_100_pct"], resultat["controle"]


def test_dim_ligne_donne_12_lignes_dans_l_ordre(cur, valeur):
    cur.execute("SELECT ordre_ligne FROM makigami.dim_ligne ORDER BY ordre_ligne")
    assert [r[0] for r in cur.fetchall()] == list(range(1, 13))
    assert valeur("""SELECT count(*) FROM makigami.ligne_equipe l
                     LEFT JOIN makigami.dim_ligne d USING (ligne) WHERE d.ligne IS NULL""") == 0

"""Tests de qualité des données (étape 6).

Ils tournent sur la base construite par src/construire_base.py, en local et dans
GitHub Actions. Un test qui échoue veut dire : un chiffre risque d'être faux
plus loin, donc on s'arrête.
"""

import pytest

# Valeurs de référence mesurées à l'étape 2, puis recalculées ici en SQL.
# Si l'une change, c'est que la source ou le nettoyage a changé : il faut comprendre pourquoi.
LIGNES_BRUT = 141_712
INCIDENTS_PERIODE = 24_644
EVENEMENTS_PERIODE = 140_060
INCIDENTS_HORS_SLA = 9_020
INCIDENTS_SANS_RESOLVED_AT = 1_546      # champ officiel vide
INCIDENTS_SANS_AUCUNE_RESOLUTION = 3    # ni resolved_at, ni ligne « Resolved »

COLONNES_PERSONNES = {"caller_id", "opened_by", "assigned_to", "resolved_by",
                      "sys_created_by", "sys_updated_by"}


# ---------------------------------------------------------------- Couche brut

def test_brut_est_complet(valeur):
    assert valeur("SELECT count(*) FROM brut.evenement") == LIGNES_BRUT
    assert valeur("SELECT count(DISTINCT number) FROM brut.evenement") == 24_918


def test_brut_a_les_36_colonnes_du_fichier(valeur):
    n = valeur("""SELECT count(*) FROM information_schema.columns
                  WHERE table_schema = 'brut' AND table_name = 'evenement'
                    AND column_name <> 'ligne_fichier'""")
    assert n == 36


# ---------------------------------------------------------------- Couche propre

def test_periode_retenue(valeur):
    assert valeur("SELECT count(DISTINCT incident) FROM propre.evenement") == INCIDENTS_PERIODE
    assert valeur("SELECT count(*) FROM propre.evenement") == EVENEMENTS_PERIODE
    assert valeur("""SELECT count(*) FROM propre.evenement
                     WHERE opened_at < '2016-02-29' OR opened_at >= '2016-06-01'""") == 0


def test_aucun_point_d_interrogation_ne_reste(cur):
    cur.execute("""SELECT column_name FROM information_schema.columns
                   WHERE table_schema = 'propre' AND table_name = 'evenement'
                     AND data_type = 'text'""")
    for (col,) in cur.fetchall():
        cur.execute(f"SELECT count(*) FROM propre.evenement WHERE {col} IN ('?', '')")
        assert cur.fetchone()[0] == 0, col


def test_etat_inconnu_moins_100_retire(valeur):
    assert valeur("SELECT count(*) FROM propre.evenement WHERE incident_state = '-100'") == 0


def test_toutes_les_heures_sont_lues(valeur):
    # Une date présente dans le CSV ne doit jamais devenir vide après conversion.
    assert valeur("""SELECT count(*) FROM brut.evenement b JOIN propre.evenement p USING (ligne_fichier)
                     WHERE (b.sys_updated_at <> '?' AND p.sys_updated_at IS NULL)
                        OR (b.opened_at <> '?' AND p.opened_at IS NULL)
                        OR (b.resolved_at <> '?' AND p.resolved_at IS NULL)
                        OR (b.closed_at <> '?' AND p.closed_at IS NULL)""") == 0


def test_dates_dans_le_bon_ordre(valeur):
    assert valeur("SELECT count(*) FROM etoile.fait_incident WHERE resolu_le < ouvert_le") == 0
    assert valeur("SELECT count(*) FROM etoile.fait_incident WHERE ferme_le < resolu_le") == 0


@pytest.mark.parametrize("schema", ["propre", "etoile"])
def test_aucune_colonne_sur_des_personnes(cur, schema):
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema = %s", (schema,))
    colonnes = {c for (c,) in cur.fetchall()}
    assert not (colonnes & COLONNES_PERSONNES)


# ---------------------------------------------------------------- Sens de made_sla

def test_made_sla_false_veut_dire_sla_depasse(cur):
    """Preuve de l'étape 2 : pour chaque priorité, les incidents « false » sont plus lents."""
    cur.execute("""SELECT priorite_id,
                          percentile_cont(0.5) WITHIN GROUP (ORDER BY delai_resolution_h)
                              FILTER (WHERE sla_respecte)     AS med_true,
                          percentile_cont(0.5) WITHIN GROUP (ORDER BY delai_resolution_h)
                              FILTER (WHERE NOT sla_respecte) AS med_false
                   FROM etoile.fait_incident GROUP BY priorite_id ORDER BY priorite_id""")
    lignes = cur.fetchall()
    assert len(lignes) == 4
    for priorite, med_true, med_false in lignes:
        assert med_false > 10 * med_true, priorite


def test_verdict_sla_ecrit_a_la_fermeture(valeur):
    # La première ligne à « false » est (presque) toujours la ligne Closed.
    part = valeur("""SELECT avg((etat_id = 8)::int)
                     FROM (SELECT DISTINCT ON (incident) incident, etat_id
                           FROM etoile.fait_evenement WHERE NOT made_sla
                           ORDER BY incident, rang) premiere_bascule""")
    assert part > 0.999


def test_nombre_d_incidents_hors_sla(valeur):
    assert valeur("SELECT count(*) FROM etoile.fait_incident WHERE NOT sla_respecte") == INCIDENTS_HORS_SLA


# ---------------------------------------------------------------- Schéma en étoile

def test_un_incident_par_ligne_et_tous_fermes(valeur):
    assert valeur("SELECT count(*) FROM etoile.fait_incident") == INCIDENTS_PERIODE
    assert valeur("""SELECT count(*) FROM (SELECT DISTINCT ON (incident) etat_id
                     FROM etoile.fait_evenement ORDER BY incident, rang DESC) d
                     WHERE etat_id <> 8""") == 0


def test_un_sejour_par_evenement_sauf_le_dernier(valeur):
    assert valeur("SELECT count(*) FROM etoile.fait_sejour") == EVENEMENTS_PERIODE - INCIDENTS_PERIODE


def test_aucune_duree_negative(valeur):
    assert valeur("SELECT count(*) FROM etoile.fait_sejour WHERE duree_h < 0") == 0
    assert valeur("""SELECT count(*) FROM etoile.fait_sejour
                     WHERE duree_avant_resolution_h > duree_h""") == 0
    assert valeur("SELECT count(*) FROM etoile.fait_incident WHERE delai_resolution_h < 0") == 0


def test_somme_des_sejours_egale_le_delai(valeur):
    """Le temps rangé dans les cases du Makigami doit égaler le délai réel, à 1 minute près."""
    ecart_max = valeur("""
        SELECT max(abs(s.total - extract(epoch FROM i.resolu_le_effectif - greatest(f.premier, i.ouvert_le)) / 3600))
        FROM (SELECT incident, sum(duree_avant_resolution_h) AS total FROM etoile.fait_sejour GROUP BY 1) s
        JOIN etoile.fait_incident i USING (incident)
        JOIN (SELECT incident, min(horodatage) AS premier FROM etoile.fait_evenement GROUP BY 1) f USING (incident)
        WHERE i.resolu_le_effectif IS NOT NULL AND i.resolu_le_effectif >= f.premier AND f.premier >= i.ouvert_le""")
    assert ecart_max < 1 / 60


def test_incidents_sans_resolution(valeur):
    assert valeur("SELECT count(*) FROM etoile.fait_incident WHERE resolu_le IS NULL") == INCIDENTS_SANS_RESOLVED_AT
    assert valeur("SELECT count(*) FROM etoile.fait_incident WHERE resolu_le_effectif IS NULL") == INCIDENTS_SANS_AUCUNE_RESOLUTION


def test_resolved_at_est_la_derniere_ligne_resolu(valeur):
    """Preuve qui autorise à reprendre la date de résolution manquante (étape 7)."""
    assert valeur("""SELECT count(*) FROM etoile.fait_incident i
                     JOIN (SELECT incident, max(horodatage) AS t FROM etoile.fait_evenement
                           WHERE etat_id = 7 GROUP BY incident) r USING (incident)
                     WHERE i.resolu_le IS NOT NULL AND i.resolu_le <> r.t""") == 0
    assert valeur("SELECT count(*) FROM etoile.fait_incident WHERE resolution_deduite") == 1_543


def test_equipe_gardee_quand_la_ligne_est_vide(valeur):
    # Une fois qu'un incident a eu une équipe, il ne redevient jamais « sans équipe ».
    assert valeur("""SELECT count(*) FROM (
                         SELECT equipe_id,
                                bool_or(equipe_id <> 0) OVER (PARTITION BY incident ORDER BY rang) AS deja_vue
                         FROM etoile.fait_evenement) e
                     WHERE equipe_id = 0 AND deja_vue""") == 0


def test_equipe_remplie_vient_bien_du_journal(valeur):
    # Sur les lignes où l'équipe est écrite, la valeur remplie est exactement celle du fichier.
    assert valeur("""SELECT count(*) FROM etoile.fait_evenement e
                     JOIN propre.evenement p ON p.ligne_fichier = e.evenement_id
                     WHERE e.equipe_renseignee
                       AND e.equipe_id <> split_part(p.assignment_group, ' ', 2)::int""") == 0

"""Étape 11 : 15 chiffres de Power BI comparés au SQL (cible : 15 sur 15 identiques).

Chaque chiffre est une mesure DAX du rapport, dans un filtre précis (un mois, une
priorité, une case de la carte, un scénario...). Le même chiffre est recalculé ici en
SQL, directement sur les tables de la base, avec la même définition.

Utilisation :
  python outils/verifier_powerbi.py
      calcule les 15 chiffres SQL et écrit la requête DAX à lancer dans Power BI
      (outils/verification_powerbi.dax, à coller dans la vue « Requête DAX »).
  python outils/verifier_powerbi.py --comparer docs/resultats/11_chiffres_powerbi.json
      compare avec les résultats de Power BI et écrit le bilan.
"""
import argparse
import json
import sys
from decimal import Decimal
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RACINE / "src"))
from config import connexion  # noqa: E402

SORTIE_SQL = RACINE / "docs" / "resultats" / "11_chiffres_sql.json"
SORTIE_BILAN = RACINE / "docs" / "resultats" / "11_verification_15_chiffres.json"
FICHIER_DAX = RACINE / "outils" / "verification_powerbi.dax"

# Les filtres sont posés sur les colonnes qu'utilisent les listes des pages (par exemple le
# libellé du scénario, pas son code) : une première version filtrait sur le code et n'a pas vu
# une mesure fausse dans la page Simulateur.
MAI = "date_ouverture_id >= '2016-05-01' and date_ouverture_id < '2016-06-01'"

# (id, page, mesure, filtre lisible, expression DAX, requête SQL)
CHIFFRES = [
    ("C01", "Direction", "Incidents", "aucun",
     "[Incidents]",
     "select count(*) from etoile.fait_incident"),
    ("C02", "Direction", "Taux de respect du SLA", "mois 2016-03",
     "CALCULATE ( [Taux de respect du SLA], Dates[libelle_mois] = \"2016-03\" )",
     "select avg(case when sla_respecte then 1.0 else 0 end) from etoile.fait_incident "
     "where date_ouverture_id >= '2016-03-01' and date_ouverture_id < '2016-04-01'"),
    ("C03", "Direction", "Délai médian (h)", "mois 2016-04",
     "CALCULATE ( [Délai médian (h)], Dates[libelle_mois] = \"2016-04\" )",
     "select percentile_cont(0.5) within group (order by delai_resolution_h) "
     "from etoile.fait_incident "
     "where date_ouverture_id >= '2016-04-01' and date_ouverture_id < '2016-05-01'"),
    ("C04", "Direction", "Délai 90e centile (h)", "priorité 4 - Basse",
     "CALCULATE ( [Délai 90e centile (h)], 'Priorités'[libelle] = \"4 - Basse\" )",
     "select percentile_cont(0.9) within group (order by delai_resolution_h) "
     "from etoile.fait_incident where priorite_id = 4 and delai_resolution_h is not null"),
    ("C05", "Direction", "Incidents hors SLA", "priorité 2 - Haute",
     "CALCULATE ( [Incidents hors SLA], 'Priorités'[libelle] = \"2 - Haute\" )",
     "select count(*) from etoile.fait_incident where priorite_id = 2 and not sla_respecte"),
    ("C06", "Direction", "Incidents par semaine complète", "aucun",
     "[Incidents par semaine complète]",
     "select avg(n) from (select d.debut_semaine, count(*) n from etoile.fait_incident f "
     "join etoile.dim_date d on d.date_id = f.date_ouverture_id "
     "where d.debut_semaine >= '2016-02-29' and d.debut_semaine + 6 <= '2016-05-31' "
     "group by d.debut_semaine) s"),
    ("C07", "Makigami", "Part du temps", "case Équipe 70 × En cours",
     "CALCULATE ( [Part du temps], 'Lignes de la carte'[ligne] = \"Équipe 70\", "
     "'Étapes'[libelle] = \"En cours\" )",
     "select sum(p.duree_h) filter (where l.ligne = 'Équipe 70' and p.etat_id = 2) "
     "/ sum(p.duree_h) from makigami.passage p "
     "left join makigami.ligne_equipe l on l.equipe_id = p.equipe_id"),
    ("C08", "Makigami", "Temps médian par passage (h)", "case Équipe 9 × Attente fournisseur",
     "CALCULATE ( [Temps médian par passage (h)], 'Lignes de la carte'[ligne] = \"Équipe 9\", "
     "'Étapes'[libelle] = \"Attente fournisseur\" )",
     "select percentile_cont(0.5) within group (order by p.duree_h) from makigami.passage p "
     "join makigami.ligne_equipe l on l.equipe_id = p.equipe_id "
     "where l.ligne = 'Équipe 9' and p.etat_id = 4"),
    ("C09", "Makigami", "Part avec retour vers une équipe déjà vue", "priorité 3 - Modérée",
     "CALCULATE ( [Part avec retour vers une équipe déjà vue], "
     "'Priorités'[libelle] = \"3 - Modérée\" )",
     "select avg(case when p.retour_equipe then 1.0 else 0 end) "
     "from makigami.parcours_incident p join etoile.fait_incident f using (incident) "
     "where f.priorite_id = 3 and p.retour_equipe is not null"),
    ("C10", "Makigami", "Part du temps en attente", "mois 2016-05",
     "CALCULATE ( [Part du temps en attente], Dates[libelle_mois] = \"2016-05\" )",
     "select sum(p.duree_h) filter (where e.est_attente) / sum(p.duree_h) "
     "from makigami.passage p join etoile.fait_incident f using (incident) "
     "join etoile.dim_etat e on e.etat_id = p.etat_id "
     f"where f.resolu_le_effectif is not null and f.{MAI}"),
    ("C11", "Tickets à risque", "Précision des alertes", "priorité 3 - Modérée",
     "CALCULATE ( [Précision des alertes], 'Priorités'[libelle] = \"3 - Modérée\" )",
     "select avg(case when a.depasse_reellement then 1.0 else 0 end) from alerte.score a "
     "join etoile.fait_incident f using (incident) "
     "where a.dans_les_20_pct and f.priorite_id = 3"),
    ("C12", "Tickets à risque", "Dépassements trouvés", "aucun",
     "[Dépassements trouvés]",
     "select count(*) filter (where dans_les_20_pct)::numeric / count(*) "
     "from alerte.score where depasse_reellement"),
    ("C13", "Tickets à risque", "Tickets signalés", "priorité 4 - Basse",
     "CALCULATE ( [Tickets signalés], 'Priorités'[libelle] = \"4 - Basse\" )",
     "select count(*) from alerte.score a join etoile.fait_incident f using (incident) "
     "where a.dans_les_20_pct and f.priorite_id = 4"),
    ("C14", "Simulateur", "SLA simulé",
     "liste « C. Check-list à l'ouverture (50 %) », hypothèse charge_forte",
     "CALCULATE ( [SLA simulé], 'Scénarios'[libelle] = \"C. Check-list à l'ouverture (50 %)\", "
     "'Résultats simulés'[hypothese] = \"charge_forte\" )",
     "select p50 / 100 from jumeau.resume where reglage = 'avril' "
     "and hypothese = 'charge_forte' and scenario_id = 'C50' and indicateur = 'taux_sla_pct'"),
    ("C15", "Simulateur", "Heures gagnées par case",
     "liste « A. Bonne équipe dès l'ouverture (75 %) », case Autres équipes × En cours",
     "CALCULATE ( [Heures gagnées par case], "
     "'Scénarios'[libelle] = \"A. Bonne équipe dès l'ouverture (75 %)\", "
     "'Lignes de la carte'[ligne] = \"Autres équipes\", 'Étapes'[libelle] = \"En cours\" )",
     "select sum(heures_moyennes) filter (where scenario_id = 'REF') "
     "- sum(heures_moyennes) filter (where scenario_id = 'A75') "
     "from jumeau.carte where ligne = 'Autres équipes' and etat_id = 2"),
]


def requete_dax():
    lignes = ",\n".join(
        f'    ROW ( "id", "{i}", "valeur", {expr} )' for i, _, _, _, expr, _ in CHIFFRES
    )
    return ("// Étape 11 : 15 chiffres du rapport, à comparer au SQL.\n"
            "// À coller dans Power BI Desktop, vue « Requête DAX », puis Exécuter.\n"
            f"EVALUATE\nUNION (\n{lignes}\n)\n")


def calculer_sql():
    res = {}
    with connexion() as c, c.cursor() as cur:
        for i, page, mesure, filtre, _, sql in CHIFFRES:
            cur.execute(sql)
            v = cur.fetchone()[0]
            res[i] = float(v) if isinstance(v, Decimal) else v
    return res


def identiques(a, b):
    # Même valeur à l'arrondi près des nombres à virgule (1 millionième relatif).
    return a is not None and b is not None and abs(a - b) <= 1e-6 * max(1.0, abs(a), abs(b))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--comparer", help="fichier JSON des résultats de Power BI")
    args = parser.parse_args()

    FICHIER_DAX.write_text(requete_dax(), encoding="utf-8")
    sql = calculer_sql()
    SORTIE_SQL.write_text(json.dumps(sql, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{len(sql)} chiffres SQL écrits dans {SORTIE_SQL.relative_to(RACINE)}")
    if not args.comparer:
        return

    pbi = json.loads(Path(args.comparer).read_text(encoding="utf-8"))["valeurs"]
    bilan = []
    for i, page, mesure, filtre, _, _ in CHIFFRES:
        ok = identiques(sql[i], pbi.get(i))
        bilan.append({"id": i, "page": page, "mesure": mesure, "filtre": filtre,
                      "sql": sql[i], "power_bi": pbi.get(i), "identiques": ok})
        print(f"{i} {'OK ' if ok else 'ÉCART'} {page:16} {mesure:42} {filtre:45} "
              f"SQL={sql[i]!r:>22}  Power BI={pbi.get(i)!r}")
    n_ok = sum(b["identiques"] for b in bilan)
    SORTIE_BILAN.write_text(json.dumps({"identiques": n_ok, "total": len(bilan),
                                        "chiffres": bilan}, indent=2, ensure_ascii=False),
                            encoding="utf-8")
    print(f"\nBilan : {n_ok} sur {len(bilan)} identiques -> {SORTIE_BILAN.relative_to(RACINE)}")


if __name__ == "__main__":
    main()

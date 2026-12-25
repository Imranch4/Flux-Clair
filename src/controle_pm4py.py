"""Étape 7 : contrôle de la carte Makigami avec PM4Py.

PM4Py (bibliothèque de référence en process mining) recompte, par sa propre méthode,
les passages d'une étape à l'autre et d'une équipe à l'autre. On compare ensuite
avec les comptes faits en SQL. Cible (étape 1) : 100 % identiques.

PM4Py reçoit seulement les événements bruts (incident, étape ou équipe, heure) et
trie lui-même. Pour les événements à la même minute, il départage par l'ordre des
lignes reçues : on lui donne la même règle que le SQL (heure, compteur, ligne).

Usage :  python src/controle_pm4py.py
Résultat : docs/resultats/07_controle_pm4py.json
"""

import json
import sys

import pandas as pd
import pm4py

from config import RACINE, connexion

SORTIE = RACINE / "docs" / "resultats" / "07_controle_pm4py.json"


def lire(cur, sql: str) -> pd.DataFrame:
    cur.execute(sql)
    return pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])


def comparer(nom: str, pm4py_comptes: dict, sql_comptes: dict) -> dict:
    cles = set(pm4py_comptes) | set(sql_comptes)
    differences = {f"{a} -> {b}": {"pm4py": pm4py_comptes.get((a, b), 0), "sql": sql_comptes.get((a, b), 0)}
                   for (a, b) in sorted(cles, key=str)
                   if pm4py_comptes.get((a, b), 0) != sql_comptes.get((a, b), 0)}
    return {
        "controle": nom,
        "paires": len(cles),
        "paires_identiques": len(cles) - len(differences),
        "total_pm4py": int(sum(pm4py_comptes.values())),
        "total_sql": int(sum(sql_comptes.values())),
        "identique_a_100_pct": not differences,
        "differences": differences,
    }


def dfg_pm4py(evenements: pd.DataFrame, activite: str) -> dict:
    log = pm4py.format_dataframe(evenements, case_id="incident", activity_key=activite,
                                 timestamp_key="horodatage")
    dfg, _, _ = pm4py.discover_dfg(log)
    return {k: int(v) for k, v in dfg.items()}


def controler() -> dict:
    with connexion() as conn, conn.cursor() as cur:
        # Événements bruts, dans l'ordre heure -> compteur -> ligne (même règle que le SQL).
        ev = lire(cur, """
            SELECT e.incident, d.code AS etape, e.equipe_id::text AS equipe, e.horodatage
            FROM etoile.fait_evenement e JOIN etoile.dim_etat d USING (etat_id)
            ORDER BY e.incident, e.rang""")

        # 1. Passages d'une étape à l'autre, comptés en SQL (ligne -> ligne suivante).
        sql_etapes = {(a, b): int(n) for a, b, n in lire(cur, """
            SELECT a.code, b.code, count(*)
            FROM (SELECT etat_id, lead(etat_id) OVER (PARTITION BY incident ORDER BY rang) AS suivant
                  FROM etoile.fait_evenement) x
            JOIN etoile.dim_etat a ON a.etat_id = x.etat_id
            JOIN etoile.dim_etat b ON b.etat_id = x.suivant
            GROUP BY 1, 2""").itertuples(index=False)}

        # 2. Passages d'une équipe à l'autre, comptés en SQL (table makigami.parcours_equipe).
        sql_equipes = {(a, b): int(n) for a, b, n in lire(cur, """
            SELECT equipe_id::text, suivante::text, count(*)
            FROM (SELECT equipe_id, lead(equipe_id) OVER (PARTITION BY incident ORDER BY num_bloc) AS suivante
                  FROM makigami.parcours_equipe) x
            WHERE suivante IS NOT NULL GROUP BY 1, 2""").itertuples(index=False)}
        total_i4 = int(lire(cur, "SELECT sum(nb_passages_equipe) AS n FROM makigami.parcours_incident").n[0])

    resultats = [comparer("étape -> étape suivante (avec les boucles)", dfg_pm4py(ev, "etape"), sql_etapes)]

    # PM4Py ne connaît pas notre « sans équipe » : on retire ces lignes, puis on garde
    # seulement les passages vers une AUTRE équipe (une équipe qui se suit elle-même n'est pas un passage).
    ev_eq = ev[ev.equipe != "0"].reset_index(drop=True)
    pm_equipes = {k: v for k, v in dfg_pm4py(ev_eq, "equipe").items() if k[0] != k[1]}
    r = comparer("équipe -> autre équipe (indice ping-pong)", pm_equipes, sql_equipes)
    r["total_I4_sql_parcours_incident"] = total_i4
    resultats.append(r)
    # Sensibilité à l'ordre : si PM4Py reçoit les lignes mélangées, il ne peut plus
    # départager les événements à la même minute comme nous. Combien de passages changent ?
    melange = ev.sample(frac=1, random_state=0).reset_index(drop=True)
    m = comparer("étape -> étape, lignes mélangées", dfg_pm4py(melange, "etape"), sql_etapes)
    sensibilite = {
        "paires_differentes": len(m["differences"]),
        "passages_deplaces": int(sum(abs(d["pm4py"] - d["sql"]) for d in m["differences"].values()) // 2),
        "explication": "écarts dus aux événements à la même minute : l'ordre heure -> compteur compte",
    }
    return {"pm4py_version": pm4py.__version__, "evenements": len(ev), "resultats": resultats,
            "sensibilite_ordre_lignes_melangees": sensibilite}


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    r = controler()
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    for x in r["resultats"]:
        etat = "OK, 100 % identiques" if x["identique_a_100_pct"] else f"{len(x['differences'])} différences"
        print(f"{x['controle']} : {x['paires_identiques']}/{x['paires']} paires, "
              f"{x['total_pm4py']} passages PM4Py, {x['total_sql']} en SQL -> {etat}")
    s = r["sensibilite_ordre_lignes_melangees"]
    print(f"Lignes mélangées : {s['paires_differentes']} paires différentes, "
          f"environ {s['passages_deplaces']} passages déplacés")
    print(f"Écrit : {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()

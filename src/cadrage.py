"""Étape 3 : chiffres de cadrage utilisés dans docs/03_cahier_des_charges.md.

- À quel moment calculer l'alerte (part des tickets encore ouverts, taux de dépassement).
- Poids de l'attente de l'utilisateur (choix de la 3e action Lean).
- Passages entre équipes observés (valeurs de départ, à confirmer en SQL à l'étape 7).

Ce sont des liens statistiques, pas des causes.

Usage :  python src/cadrage.py
"""

import json
import sys
from pathlib import Path

import numpy as np

from faisabilite import RACINE, charger

SORTIE = RACINE / "docs" / "resultats" / "03_cadrage.json"
DEBUT, FIN = "2016-02-29", "2016-06-01"  # période retenue à l'étape 2


def sequence_groupes(groupes):
    """Équipes successives d'un incident (une ligne sans groupe garde le groupe précédent)."""
    seq = []
    for g in groupes.ffill().dropna():
        if not seq or g != seq[-1]:
            seq.append(g)
    return seq


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    df = charger()
    df = df[(df.opened_at >= DEBUT) & (df.opened_at < FIN)]
    g = df.groupby("number")
    fin = g.tail(1).set_index("number")
    depasse = fin.made_sla == "false"
    delai_h = (fin.resolved_at - fin.opened_at).dt.total_seconds() / 3600
    r: dict = {"incidents_periode": int(len(fin)), "taux_depassement": round(float(depasse.mean()), 3),
               "incidents_sans_resolved_at": int(fin.resolved_at.isna().sum())}

    r["alerte_selon_instant_T"] = {}
    for t in [0, 1, 4, 8, 24, 72]:
        ouvert = delai_h.isna() | (delai_h > t)
        r["alerte_selon_instant_T"][f"{t}h"] = {
            "encore_non_resolus": int(ouvert.sum()),
            "part_non_resolus": round(float(ouvert.mean()), 3),
            "taux_depassement_parmi_eux": round(float(depasse[ouvert].mean()), 3),
            "part_des_depassements_encore_ouverts": round(float(depasse[ouvert].sum() / depasse.sum()), 3),
        }

    attente_util = g.incident_state.agg(lambda s: bool((s == "Awaiting User Info").any()))
    r["attente_utilisateur"] = {
        "incidents": int(attente_util.sum()),
        "part": round(float(attente_util.mean()), 3),
        "taux_depassement_avec": round(float(depasse[attente_util].mean()), 3),
        "taux_depassement_sans": round(float(depasse[~attente_util].mean()), 3),
    }

    seq = g.assignment_group.agg(sequence_groupes)
    n_groupes = seq.map(len)
    retour = seq.map(lambda l: len(l) != len(set(l)))
    r["equipes"] = {
        "part_une_seule_equipe_parmi_incidents_avec_equipe": round(float((n_groupes[n_groupes > 0] == 1).mean()), 3),
        "incidents_retour_equipe_deja_visitee": int(retour.sum()),
        "part_retour_equipe_deja_visitee": round(float(retour.mean()), 3),
        "taux_depassement_selon_nb_equipes": {
            str(k): {"incidents": int(v["count"]), "taux": round(float(v["mean"]), 3)}
            for k, v in depasse.groupby(n_groupes.clip(upper=4)).agg(["count", "mean"]).iterrows()},
    }

    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=2))
    print(f"\nÉcrit : {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()

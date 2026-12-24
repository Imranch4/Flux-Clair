"""Étape 2 : contrôles de faisabilité sur le journal d'incidents UCI 498.

Calcule tous les chiffres cités dans docs/02_faisabilite.md et les écrit dans
docs/resultats/02_faisabilite.json, pour qu'on puisse les recalculer à tout moment.

Usage :  python src/faisabilite.py
Prérequis : python src/telecharger_donnees.py
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

RACINE = Path(__file__).resolve().parent.parent
CSV = RACINE / "data" / "raw" / "uci_498" / "incident_event_log.csv"
SORTIE = RACINE / "docs" / "resultats" / "02_faisabilite.json"
DATES = ["opened_at", "sys_created_at", "sys_updated_at", "resolved_at", "closed_at"]


def charger() -> pd.DataFrame:
    # Dans ce fichier, une valeur manquante est écrite "?".
    df = pd.read_csv(CSV, dtype=str, keep_default_na=False).replace("?", np.nan)
    for c in DATES:
        df[c] = pd.to_datetime(df[c], format="%d/%m/%Y %H:%M")
    for c in ["sys_mod_count", "reassignment_count", "reopen_count"]:
        df[c] = df[c].astype(int)
    # Beaucoup d'événements ont la même minute : on ordonne par compteur de mises à jour.
    return df.sort_values(["number", "sys_mod_count", "sys_updated_at"], kind="stable")


def parcours_made_sla(valeurs: pd.Series) -> str:
    """Résume l'évolution de made_sla dans la vie d'un incident."""
    s = "".join("V" if v == "true" else "F" for v in valeurs)
    if "F" not in s:
        return "toujours true"
    if "V" not in s:
        return "toujours false"
    premier_f = s.index("F")
    if s.startswith("V") and "V" not in s[premier_f:]:
        return "true puis false, sans retour"
    if s.startswith("F") and "F" not in s[s.index("V"):]:
        return "false puis true, sans retour"
    return "autre"


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    df = charger()
    g = df.groupby("number")
    premiere, derniere = g.head(1).set_index("number"), g.tail(1).set_index("number")
    r: dict = {}

    # 1. Taille
    r["lignes"], r["colonnes"] = df.shape
    r["incidents"] = int(df["number"].nunique())
    r["lignes_par_incident"] = g.size().describe().round(1).to_dict()

    # 2. Dates
    r["periode_ouverture"] = [str(df.opened_at.min()), str(df.opened_at.max())]
    r["periode_mises_a_jour"] = [str(df.sys_updated_at.min()), str(df.sys_updated_at.max())]
    ouv = premiere.opened_at
    r["part_ouverts_29fev_31mai_2016"] = round(
        float(((ouv >= "2016-02-29") & (ouv < "2016-06-01")).mean()), 4)
    r["ouvertures_par_mois"] = {str(k): int(v) for k, v in
                                ouv.dt.to_period("M").value_counts().sort_index().items()}
    r["ouvertures_par_jour_semaine_lundi0"] = {
        int(k): int(v) for k, v in ouv.dt.day_of_week.value_counts().sort_index().items()}
    r["incoherences_dates"] = {
        "resolu_avant_ouverture": int((derniere.resolved_at < derniere.opened_at).sum()),
        "ferme_avant_resolution": int((derniere.closed_at < derniere.resolved_at).sum()),
    }
    ecart = (derniere.closed_at - derniere.resolved_at).dt.total_seconds() / 86400
    r["jours_resolution_a_fermeture"] = ecart.describe(percentiles=[.1, .5, .9]).round(2).to_dict()

    # 3. Valeurs manquantes (part des lignes)
    r["part_manquante_par_colonne"] = {c: round(float(df[c].isna().mean()), 4)
                                       for c in df.columns if df[c].isna().any()}
    r["incidents_sans_resolved_at"] = int(derniere.resolved_at.isna().sum())

    # 4. Doublons
    r["doublons_lignes_identiques"] = int(df.duplicated().sum())
    r["doublons_incident_et_compteur"] = int(df.duplicated(["number", "sys_mod_count"]).sum())
    r["evenements_meme_minute_meme_incident"] = int(df.duplicated(["number", "sys_updated_at"]).sum())

    # 5. Complétude du journal
    r["premier_etat_observe"] = premiere.incident_state.value_counts().to_dict()
    r["dernier_etat_observe"] = derniere.incident_state.value_counts().to_dict()
    trous = g.sys_mod_count.agg(lambda s: int((s.diff().dropna() > 1).sum()))
    r["incidents_avec_mises_a_jour_absentes"] = int((trous > 0).sum())
    r["lignes_etat_moins_100"] = int((df.incident_state == "-100").sum())
    r["incidents_rouverts"] = int((derniere.reopen_count > 0).sum())
    r["groupes_distincts"] = int(df.assignment_group.nunique())

    # 6. Sens de made_sla
    r["made_sla_parcours"] = g.made_sla.agg(parcours_made_sla).value_counts().to_dict()
    r["made_sla_final"] = derniere.made_sla.value_counts().to_dict()
    delai_h = (derniere.resolved_at - derniere.opened_at).dt.total_seconds() / 3600
    tab = (pd.DataFrame({"priorite": derniere.priority, "made_sla": derniere.made_sla,
                         "delai_h": delai_h})
           .groupby(["priorite", "made_sla"]).delai_h
           .agg(incidents="count", mediane_h="median"))
    r["delai_ouverture_resolution_h"] = {f"{p} | made_sla={m}": {k: round(float(v), 1)
                                         for k, v in ligne.items()}
                                         for (p, m), ligne in tab.iterrows()}
    df["h_ecoulees"] = (df.sys_updated_at - df.opened_at).dt.total_seconds() / 3600
    bascule = df[df.made_sla == "false"].groupby("number").head(1)
    r["heures_ecoulees_a_la_bascule_false"] = (
        bascule.groupby("priority").h_ecoulees.describe(percentiles=[.05, .5])
        .round(1)[["count", "min", "5%", "50%", "max"]].to_dict(orient="index"))
    # À quel moment du ticket la valeur false est-elle écrite ?
    r["etat_de_la_ligne_de_bascule_false"] = bascule.incident_state.value_counts().to_dict()
    r["bascule_false_a_ou_apres_resolution"] = int((bascule.sys_updated_at >= bascule.resolved_at).sum())

    SORTIE.parent.mkdir(parents=True, exist_ok=True)
    SORTIE.write_text(json.dumps(r, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
    print(json.dumps(r, ensure_ascii=False, indent=2, default=str))
    print(f"\nÉcrit : {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()

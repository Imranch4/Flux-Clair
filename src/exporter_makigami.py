"""Exporte la carte Makigami et les indicateurs en Markdown (pour la documentation).

Usage :  python src/exporter_makigami.py
Résultat : docs/resultats/07_makigami.md
"""

import sys

from config import RACINE, connexion

SORTIE = RACINE / "docs" / "resultats" / "07_makigami.md"
ETAPES = ["Nouveau", "En cours", "Attente utilisateur", "Attente fournisseur",
          "Attente problème", "Attente preuve", "Résolu"]


def fr(x, decimales=1) -> str:
    return "" if x is None else f"{x:,.{decimales}f}".replace(",", " ").replace(".", ",")


def tableau(cur, colonne: str, decimales: int) -> list[str]:
    cur.execute(f"""SELECT ligne, ordre_ligne, etape, {colonne}, faible_effectif
                    FROM makigami.case_carte""")
    cases, ordre = {}, {}
    for ligne, o, etape, v, faible in cur.fetchall():
        cases[(ligne, etape)] = fr(v, decimales) + (" *" if faible else "")
        ordre[ligne] = o
    lignes = ["| Équipe | " + " | ".join(ETAPES) + " |", "|---|" + "---:|" * len(ETAPES)]
    for ligne in sorted(ordre, key=ordre.get):
        lignes.append(f"| {ligne} | " + " | ".join(cases.get((ligne, e), "·") for e in ETAPES) + " |")
    return lignes


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with connexion() as conn, conn.cursor() as cur:
        md = ["# Carte Makigami calculée (étape 7)", "",
              "Généré par `src/exporter_makigami.py`. Lignes : les 10 équipes qui cumulent le plus "
              "de temps écoulé. `*` = moins de 30 incidents dans la case. `·` = case vide.", "",
              "## Part du temps écoulé avant résolution (%)", ""]
        md += tableau(cur, "part_du_temps_pct", 1)
        md += ["", "## Durée médiane d'un passage dans la case (heures écoulées)", ""]
        md += tableau(cur, "mediane_h", 1)
        md += ["", "## Nombre d'incidents passés par la case", ""]
        md += tableau(cur, "nb_incidents", 0)
        md += ["", "## Flèches entre les cases", "", "| Type | Nombre |", "|---|---:|"]
        cur.execute("SELECT type_fleche, sum(nb) FROM makigami.fleche GROUP BY 1 ORDER BY 2 DESC")
        md += [f"| {t} | {fr(n, 0)} |" for t, n in cur.fetchall()]
        md += ["", "## Indicateurs", "", "| Code | Indicateur | Valeur | Unité |", "|---|---|---:|---|"]
        cur.execute("SELECT code, indicateur, valeur, unite FROM makigami.indicateur")
        md += [f"| {c} | {i} | {fr(v, 0 if v == int(v) else 3 if u == 'passages' else 2)} | {u} |"
               for c, i, v, u in cur.fetchall()]
    SORTIE.write_text("\n".join(md) + "\n", encoding="utf-8")
    print(f"Écrit : {SORTIE.relative_to(RACINE)}")


if __name__ == "__main__":
    main()

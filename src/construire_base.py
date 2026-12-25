"""Construit toute la base depuis zéro : brut -> propre -> etoile -> makigami -> alerte.

Usage :
    python src/telecharger_donnees.py   (une fois)
    python src/construire_base.py

On peut le relancer autant de fois qu'on veut : chaque couche est effacée puis
reconstruite, ce qui donne toujours le même résultat.
"""

import sys
import time

from config import RACINE, connexion

CSV = RACINE / "data" / "raw" / "uci_498" / "incident_event_log.csv"
DOSSIER_SQL = RACINE / "sql"


def executer_fichier(cur, nom: str) -> None:
    debut = time.perf_counter()
    cur.execute((DOSSIER_SQL / nom).read_text(encoding="utf-8"))
    print(f"  {nom} ({time.perf_counter() - debut:.1f} s)")


def charger_brut(cur) -> None:
    """Copie le CSV dans brut.evenement avec COPY (le moyen le plus rapide de PostgreSQL)."""
    with open(CSV, encoding="utf-8") as f:
        entete = f.readline().strip().split(",")
        colonnes = ", ".join(entete)
        with cur.copy(f"COPY brut.evenement ({colonnes}) FROM STDIN WITH (FORMAT csv)") as copie:
            while bloc := f.read(1 << 20):
                copie.write(bloc)
    cur.execute("SELECT count(*) FROM brut.evenement")
    print(f"  CSV copié : {cur.fetchone()[0]:,} lignes".replace(",", " "))


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    if not CSV.exists():
        raise SystemExit("CSV absent : lance d'abord python src/telecharger_donnees.py")
    with connexion() as conn, conn.cursor() as cur:
        print("Couche brut")
        executer_fichier(cur, "00_brut.sql")
        charger_brut(cur)
        print("Couche propre")
        executer_fichier(cur, "01_propre.sql")
        print("Couche etoile")
        executer_fichier(cur, "02_etoile.sql")
        print("Couche makigami")
        executer_fichier(cur, "03_makigami.sql")
        print("Couche alerte (données à l'ouverture + 1 h)")
        executer_fichier(cur, "04_alerte.sql")
        for table in ["propre.evenement", "etoile.fait_incident",
                      "etoile.fait_evenement", "etoile.fait_sejour", "makigami.passage",
                      "alerte.situation_t"]:
            cur.execute(f"SELECT count(*) FROM {table}")
            print(f"  {table} : {cur.fetchone()[0]:,} lignes".replace(",", " "))
    # Le "with" valide tout d'un coup (une seule transaction) : si une étape échoue,
    # la base garde son état précédent au lieu d'être à moitié construite.
    print("Base construite.")


if __name__ == "__main__":
    main()

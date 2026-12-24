"""Télécharge le journal d'incidents de l'UCI (dataset 498) et vérifie son empreinte.

Source : Amaral, C., Fantinato, M., & Peres, S. (2018). Incident management
process enriched event log [Dataset]. UCI Machine Learning Repository.
https://doi.org/10.24432/C57S4H — licence CC BY 4.0.

Usage :  python src/telecharger_donnees.py
Résultat : data/raw/uci_498/incident_event_log.csv
"""

import hashlib
import sys
import urllib.request
import zipfile
from pathlib import Path

URL = (
    "https://archive.ics.uci.edu/static/public/498/"
    "incident+management+process+enriched+event+log.zip"
)
# Empreinte SHA-256 du fichier .zip téléchargé le 2026-12-24.
# Si elle change, le fichier source a changé : on s'arrête pour le vérifier.
EMPREINTE_ZIP = "6294e29a311647306bfdfc85783f7df66517c197b9cd49aa5ee36ba9c525d1d6"

DOSSIER = Path(__file__).resolve().parent.parent / "data" / "raw" / "uci_498"
FICHIER_ZIP = DOSSIER / "uci_498.zip"


def sha256(chemin: Path) -> str:
    h = hashlib.sha256()
    with open(chemin, "rb") as f:
        for bloc in iter(lambda: f.read(1 << 20), b""):
            h.update(bloc)
    return h.hexdigest()


def extraire(zip_path: Path, cible: Path) -> list[Path]:
    """Extrait le zip en refusant tout chemin qui sortirait du dossier cible."""
    cible = cible.resolve()
    extraits = []
    with zipfile.ZipFile(zip_path) as z:
        for info in z.infolist():
            destination = (cible / info.filename).resolve()
            if cible not in destination.parents and destination != cible:
                raise RuntimeError(f"Chemin refusé dans le zip : {info.filename}")
            z.extract(info, cible)
            if not info.is_dir():
                extraits.append(destination)
    return extraits


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    DOSSIER.mkdir(parents=True, exist_ok=True)
    if not FICHIER_ZIP.exists():
        print(f"Téléchargement de {URL}")
        urllib.request.urlretrieve(URL, FICHIER_ZIP)

    empreinte = sha256(FICHIER_ZIP)
    print(f"SHA-256 du zip : {empreinte}")
    if EMPREINTE_ZIP and empreinte != EMPREINTE_ZIP:
        sys.exit("L'empreinte ne correspond pas : le fichier source a changé. Arrêt.")

    for f in extraire(FICHIER_ZIP, DOSSIER):
        print(f"Extrait : {f.relative_to(DOSSIER.parent.parent.parent)} "
              f"({f.stat().st_size / 1e6:.1f} Mo)")


if __name__ == "__main__":
    main()

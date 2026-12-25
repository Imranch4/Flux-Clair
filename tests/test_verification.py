"""Étape 11 : les chiffres vérifiés dans Power BI restent vrais quand la base est reconstruite."""
import json
import sys
from decimal import Decimal
from pathlib import Path

import pytest

RACINE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(RACINE / "outils"))
from verifier_powerbi import CHIFFRES, identiques  # noqa: E402

POWER_BI = json.loads((RACINE / "docs" / "resultats" / "11_chiffres_powerbi.json")
                      .read_text(encoding="utf-8"))["valeurs"]
BILAN = json.loads((RACINE / "docs" / "resultats" / "11_verification_15_chiffres.json")
                   .read_text(encoding="utf-8"))


def test_le_bilan_publie_dit_15_sur_15():
    assert BILAN["total"] == 15 and BILAN["identiques"] == 15
    assert len(CHIFFRES) == 15 and len(POWER_BI) == 15


@pytest.mark.parametrize("chiffre", CHIFFRES, ids=[c[0] for c in CHIFFRES])
def test_le_sql_donne_encore_le_chiffre_de_power_bi(cur, chiffre):
    i, page, *_, sql = chiffre
    if page == "Simulateur":
        # En CI, le jumeau tourne en mode rapide (10 simulations) : ses chiffres changent.
        cur.execute("SELECT valeur FROM jumeau.parametre WHERE cle = 'nb_simulations'")
        if int(cur.fetchone()[0]) < 100:
            pytest.skip("jumeau en mode rapide : chiffres du simulateur non comparables")
    cur.execute(sql)
    v = cur.fetchone()[0]
    v = float(v) if isinstance(v, Decimal) else v
    assert identiques(v, POWER_BI[i]), f"{i} : SQL {v} != Power BI {POWER_BI[i]}"

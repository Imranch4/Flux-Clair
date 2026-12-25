import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from config import connexion  # noqa: E402


@pytest.fixture(scope="session")
def cur():
    with connexion(autocommit=True) as conn, conn.cursor() as c:
        yield c


@pytest.fixture
def valeur(cur):
    """Exécute une requête et renvoie la première valeur."""
    def _valeur(sql: str, *params):
        cur.execute(sql, params)
        return cur.fetchone()[0]
    return _valeur

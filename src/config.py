"""Connexion à PostgreSQL.

Les réglages viennent des variables d'environnement, sinon du fichier .env.
Le mot de passe n'est jamais affiché ni écrit ailleurs.
"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

RACINE = Path(__file__).resolve().parent.parent
# override=False : une variable déjà définie (par exemple dans GitHub Actions) garde sa valeur.
load_dotenv(RACINE / ".env", override=False)


def connexion(autocommit: bool = False) -> psycopg.Connection:
    mot_de_passe = os.environ.get("POSTGRES_PASSWORD")
    if not mot_de_passe:
        raise SystemExit("POSTGRES_PASSWORD est vide : remplis le fichier .env (voir .env.example).")
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "localhost"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        dbname=os.environ.get("POSTGRES_DB", "flux_clair"),
        user=os.environ.get("POSTGRES_USER", "flux_clair"),
        password=mot_de_passe,
        autocommit=autocommit,
        # Les dates du journal n'ont pas de fuseau : on travaille en UTC pour ne rien décaler.
        options="-c TimeZone=UTC",
    )

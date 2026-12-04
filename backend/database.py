from __future__ import annotations
import os
from pathlib import Path
from typing import Any
import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parents[1]


# Ouvre une connexion PostgreSQL avec les réglages de l'environnement.
def connect() -> psycopg.Connection:
    load_dotenv(ROOT / ".env")
    return psycopg.connect(
        host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.getenv("POSTGRES_PORT", "5433")),
        dbname="mobility",
        user="mobility",
        password=os.getenv("APP_DB_PASSWORD"),
        connect_timeout=3,
        row_factory=dict_row,
    )


# Exécute une requête de lecture et renvoie toutes les lignes.
def fetch_all(query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    with connect() as connection:
        return connection.execute(query, params).fetchall()


# Indique si PostgreSQL répond.
def database_is_up() -> bool:
    try:
        fetch_all("SELECT 1")
    except psycopg.Error:
        return False
    return True
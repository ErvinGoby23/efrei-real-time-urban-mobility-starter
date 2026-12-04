from __future__ import annotations
import os
from pathlib import Path
from typing import Any, Callable
import pandas as pd
import psycopg
from cassandra.cluster import Cluster, NoHostAvailable
from cassandra.concurrent import execute_concurrent_with_args
from dotenv import load_dotenv
from cassandra.policies import DCAwareRoundRobinPolicy

ROOT = Path(__file__).resolve().parents[1]
SCHEMAS = ROOT / "database"


# Erreur de chargement dans une base.
class LoadError(Exception):
    pass


# Relit la dernière collecte nettoyée (véhicules et météo).
def read_latest(directory: Path) -> tuple[pd.DataFrame, dict[str, Any] | None]:
    files = sorted((directory / "silver" / "vehicles").glob("*.parquet"))
    if not files:
        raise LoadError("aucune donnée Silver à charger")
    df = pd.read_parquet(files[-1])

    weather_file = directory / "silver" / "weather" / files[-1].name
    if not weather_file.exists():
        return df, None
    return df, to_rows(pd.read_parquet(weather_file))[0]


# Transforme le tableau en lignes, les valeurs manquantes devenant None.
def to_rows(df: pd.DataFrame) -> list[dict[str, Any]]:
    clean = df.astype(object).where(df.notna(), None)
    return [
        {
            key: value.to_pydatetime() if isinstance(value, pd.Timestamp) else value
            for key, value in row.items()
        }
        for row in clean.to_dict("records")
    ]


# Prépare la requête d'insertion PostgreSQL à partir des noms de colonnes.
def _insert_sql(table: str, columns: list[str]) -> str:
    values = ", ".join(f"%({name})s" for name in columns)
    return f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({values})"


# Remplace l'état actuel dans PostgreSQL, en une seule transaction.
def load_postgres(
    connection: Any, rows: list[dict[str, Any]], weather: dict[str, Any] | None
) -> None:
    with connection.cursor() as cursor:
        cursor.execute((SCHEMAS / "postgres.sql").read_text(encoding="utf-8"))
        cursor.execute("DELETE FROM vehicles_current")
        if rows:
            cursor.executemany(_insert_sql("vehicles_current", list(rows[0])), rows)
        if weather:
            cursor.execute("DELETE FROM weather_current")
            cursor.execute(_insert_sql("weather_current", list(weather)), weather)


# Crée le keyspace et les tables Cassandra s'ils n'existent pas.
def create_cassandra_schema(session: Any) -> None:
    text = (SCHEMAS / "cassandra.cql").read_text(encoding="utf-8")
    lines = [line for line in text.splitlines() if not line.startswith("--")]
    for statement in "\n".join(lines).split(";"):
        if statement.strip():
            session.execute(statement)


# Ajoute le snapshot à l'historique Cassandra.
def load_cassandra(
    session: Any, rows: list[dict[str, Any]], weather: dict[str, Any] | None
) -> None:
    create_cassandra_schema(session)
    if rows:
        columns = list(rows[0])
        marks = ", ".join("?" for _ in columns)
        insert = session.prepare(
            f"INSERT INTO mobility.vehicle_history ({', '.join(columns)}) "
            f"VALUES ({marks})"
        )
        values = [tuple(row[name] for name in columns) for row in rows]
        execute_concurrent_with_args(session, insert, values, concurrency=50)
    if weather:
        _insert_by_day(session, "weather_history", weather)


# Ajoute une ligne à une table Cassandra partitionnée par jour.
def _insert_by_day(session: Any, table: str, record: dict[str, Any]) -> None:
    record = {"day": record["snapshot_at"].date(), **record}
    columns = list(record)
    marks = ", ".join("?" for _ in columns)
    insert = session.prepare(
        f"INSERT INTO mobility.{table} ({', '.join(columns)}) VALUES ({marks})"
    )
    session.execute(insert, tuple(record.values()))


# Ajoute les indicateurs d'une collecte à l'historique PostgreSQL.
def load_postgres_kpis(connection: Any, kpis: dict[str, Any]) -> None:
    with connection.cursor() as cursor:
        cursor.execute((SCHEMAS / "postgres.sql").read_text(encoding="utf-8"))
        query = _insert_sql("kpi_history", list(kpis))
        cursor.execute(f"{query} ON CONFLICT (snapshot_at) DO NOTHING", kpis)


# Ajoute les indicateurs d'une collecte à l'historique Cassandra.
def load_cassandra_kpis(session: Any, kpis: dict[str, Any]) -> None:
    create_cassandra_schema(session)
    _insert_by_day(session, "kpi_by_day", kpis)


# Ouvre les deux bases et applique l'écriture prévue pour chacune.
def _write(
    to_postgres: Callable[[Any], None], to_cassandra: Callable[[Any], None]
) -> None:
    load_dotenv(ROOT / ".env")
    password = os.getenv("APP_DB_PASSWORD")
    if not password:
        raise LoadError("APP_DB_PASSWORD manque dans .env")

    try:
        with psycopg.connect(
            host=os.getenv("POSTGRES_HOST", "127.0.0.1"),
            port=int(os.getenv("POSTGRES_PORT", "5433")),
            dbname="mobility", user="mobility", password=password,
            connect_timeout=10,
        ) as connection:
            to_postgres(connection)
    except psycopg.Error as exc:
        raise LoadError(f"PostgreSQL : {exc}") from exc

    cluster = Cluster(
        [os.getenv("CASSANDRA_HOST", "127.0.0.1")],
        port=int(os.getenv("CASSANDRA_PORT", "9042")),
        protocol_version=5,
        load_balancing_policy=DCAwareRoundRobinPolicy(local_dc="datacenter1"),
    )
    try:
        to_cassandra(cluster.connect())
    except NoHostAvailable as exc:
        raise LoadError(f"Cassandra injoignable : {exc}") from exc
    finally:
        cluster.shutdown()


# Charge la dernière collecte Silver dans les deux bases.
def load_latest(directory: Path) -> None:
    df, weather = read_latest(directory)
    rows = to_rows(df)
    _write(
        lambda connection: load_postgres(connection, rows, weather),
        lambda session: load_cassandra(session, rows, weather),
    )


# Charge les indicateurs Gold dans les deux bases.
def load_kpis(kpis: dict[str, Any]) -> None:
    record = to_rows(pd.DataFrame([kpis]))[0]
    _write(
        lambda connection: load_postgres_kpis(connection, record),
        lambda session: load_cassandra_kpis(session, record),
    )

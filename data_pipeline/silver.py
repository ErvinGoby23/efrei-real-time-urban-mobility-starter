from __future__ import annotations
import json
import logging
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any
import pandas as pd
from data_pipeline.load import LoadError, load_latest
from data_pipeline.logs import setup_logging

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
logger = logging.getLogger("data_pipeline.silver")

# Boîte englobante large autour de Paris : écarte les positions aberrantes.

LAT_MIN, LAT_MAX = 48.6, 49.1
LON_MIN, LON_MAX = 2.0, 2.7

CRITICAL_BELOW = 20.0
LOW_BELOW = 40.0
CLOCK_TOLERANCE = timedelta(minutes=5)
STALE_AFTER = timedelta(hours=24)
MAX_RANGE_KM = 150.0

SOURCE_COLUMNS = [
    "bike_id", "vehicle_type_id", "lat", "lon", "current_fuel_percent",
    "current_range_meters", "is_disabled", "is_reserved", "last_reported",
]
OUTPUT_COLUMNS = [
    "bike_id", "vehicle_type_id", "lat", "lon", "battery_percent",
    "range_km", "is_disabled", "is_reserved", "is_available",
    "battery_level", "last_reported", "is_stale", "snapshot_at",
]

# Champ météo source : (nom propre, minimum, maximum).
WEATHER_FIELDS = {
    "temperature_2m": ("temperature_c", -50.0, 60.0),
    "relative_humidity_2m": ("humidity_percent", 0.0, 100.0),
    "precipitation": ("precipitation_mm", 0.0, 500.0),
    "wind_speed_10m": ("wind_speed_kmh", 0.0, 400.0),
}


# Convertit une valeur en booléen, sinon la laisse inconnue.
def _to_bool(value: Any) -> bool | None:
    return bool(value) if value in (True, False) else None


# Classe la batterie : critique, faible, correcte ou inconnue.
def battery_level(percent: float) -> str:
    if pd.isna(percent):
        return "unknown"
    if percent < CRITICAL_BELOW:
        return "critical"
    if percent < LOW_BELOW:
        return "low"
    return "ok"


# Nettoie les véhicules : coordonnées, unités, dates et doublons.
def transform_vehicles(
    raw: list[dict[str, Any]], snapshot_at: datetime
) -> pd.DataFrame:
    rows = [item for item in raw if isinstance(item, dict)]
    df = pd.DataFrame(rows).reindex(columns=SOURCE_COLUMNS)

    # Identifiant et position obligatoires.
    ids = df["bike_id"].astype("string").str.strip()
    df["bike_id"] = ids.mask(ids == "")
    for column in ("lat", "lon", "current_fuel_percent",
                   "current_range_meters", "last_reported"):
        df[column] = pd.to_numeric(df[column], errors="coerce").astype("float64")
    valid = (
        df["bike_id"].notna()
        & df["lat"].between(LAT_MIN, LAT_MAX)
        & df["lon"].between(LON_MIN, LON_MAX)
    )
    df = df[valid].copy()

    # Unités : fraction 0-1 vers %, mètres vers km. Hors bornes : inconnu.
    fuel = df["current_fuel_percent"]
    df["battery_percent"] = (fuel.where(fuel.between(0, 1)) * 100).round(1)
    meters = df["current_range_meters"]
    valid_meters = meters.where(meters.between(0, MAX_RANGE_KM * 1000))
    df["range_km"] = (valid_meters / 1000).round(2)

    # Dates : timestamp Unix vers UTC ; une date dans le futur est rejetée.
    reported = pd.to_datetime(
        df["last_reported"].where(df["last_reported"] > 0),
        unit="s", utc=True, errors="coerce",
    )
    df["last_reported"] = reported.where(reported <= snapshot_at + CLOCK_TOLERANCE)
    # Fraîcheur : remontée trop ancienne ou date inconnue.
    df["is_stale"] = ~(df["last_reported"] >= snapshot_at - STALE_AFTER)
    df["snapshot_at"] = pd.Timestamp(snapshot_at).tz_convert("UTC")

    # Doublons : on garde la remontée la plus récente.
    df = df.sort_values("last_reported", na_position="first", kind="stable")
    df = df.drop_duplicates(subset="bike_id", keep="last")

    # Règle métier simplifiée : ni désactivé ni réservé (inconnu = indisponible).
    for column in ("is_disabled", "is_reserved"):
        df[column] = df[column].map(_to_bool).astype("boolean")
    df["is_available"] = (~df["is_disabled"] & ~df["is_reserved"]).fillna(False)
    df["battery_level"] = df["battery_percent"].map(battery_level)

    type_ids = df["vehicle_type_id"].astype("string")
    df["vehicle_type_id"] = type_ids.fillna("unknown")

    return df[OUTPUT_COLUMNS].sort_values("bike_id").reset_index(drop=True)


# Convertit en nombre et rejette les valeurs hors limites.
def _number(value: Any, low: float, high: float) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    return number if low <= number <= high else None


# Convertit l'heure de Paris de la météo en UTC.
def _observed_at(value: Any) -> str | None:
    moment = pd.to_datetime(value, errors="coerce")
    if pd.isna(moment):
        return None
    local = moment.tz_localize("Europe/Paris", ambiguous=True,
                               nonexistent="shift_forward")
    return local.tz_convert("UTC").isoformat()


# Nettoie la réponse météo.
def transform_weather(payload: dict[str, Any], snapshot_at: datetime) -> dict[str, Any]:
    current = payload.get("current") or {}
    clean: dict[str, Any] = {
        name: _number(current.get(source), low, high)
        for source, (name, low, high) in WEATHER_FIELDS.items()
    }
    clean["observed_at"] = _observed_at(current.get("time"))
    clean["snapshot_at"] = snapshot_at.isoformat()
    return clean


# Enregistre un tableau propre au format Parquet.
def save_parquet(df: pd.DataFrame, directory: Path, source: str, name: str) -> None:
    folder = directory / "silver" / source
    folder.mkdir(parents=True, exist_ok=True)
    df.to_parquet(folder / f"{name}.parquet", index=False)


# Met la météo propre sous forme de tableau avec les bons types.
def weather_frame(clean: dict[str, Any]) -> pd.DataFrame:
    df = pd.DataFrame([clean])
    for column, _, _ in WEATHER_FIELDS.values():
        df[column] = df[column].astype("float64")
    for column in ("observed_at", "snapshot_at"):
        df[column] = pd.to_datetime(df[column], utc=True, format="ISO8601")
    return df


# Nettoie la dernière collecte Bronze et l'enregistre dans Silver.
def process_latest(directory: Path) -> int | None:
    files = sorted((directory / "bronze" / "vehicles").glob("*.json"))
    if not files:
        return None
    source = files[-1]
    snapshot_at = datetime.strptime(source.stem, "%Y%m%dT%H%M%S_%fZ")
    snapshot_at = snapshot_at.replace(tzinfo=timezone.utc)

    df = transform_vehicles(json.loads(source.read_text(encoding="utf-8")), snapshot_at)
    save_parquet(df, directory, "vehicles", source.stem)

    weather_file = directory / "bronze" / "weather" / source.name
    if weather_file.exists():
        payload = json.loads(weather_file.read_text(encoding="utf-8"))
        weather = weather_frame(transform_weather(payload, snapshot_at))
        save_parquet(weather, directory, "weather", source.stem)
    return len(df)


# Lance le nettoyage puis le chargement dans les bases.
def main() -> int:
    setup_logging()
    count = process_latest(DATA_DIR)
    if count is None:
        logger.error("Aucune donnée Bronze : lance d'abord python -m data_pipeline.bronze")
        return 1
    logger.info("Véhicules nettoyés : %s", count)
    try:
        load_latest(DATA_DIR)
    except LoadError as exc:
        logger.error("Chargement impossible : %s", exc)
        return 1
    logger.info("Chargés dans PostgreSQL et Cassandra")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

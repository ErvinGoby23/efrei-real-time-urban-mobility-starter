from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

import pandas as pd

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


def _to_bool(value: Any) -> bool | None:
    return bool(value) if value in (True, False) else None


def battery_level(percent: float) -> str:
    if pd.isna(percent):
        return "unknown"
    if percent < CRITICAL_BELOW:
        return "critical"
    if percent < LOW_BELOW:
        return "low"
    return "ok"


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
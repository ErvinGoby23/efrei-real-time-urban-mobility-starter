from __future__ import annotations
import logging
from pathlib import Path
from typing import Any
import pandas as pd
from data_pipeline.load import LoadError, load_kpis
from data_pipeline.logs import setup_logging

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
logger = logging.getLogger("data_pipeline.gold")


# Calcule la moyenne arrondie, ou rien si aucune valeur n'est connue.
def _average(values: pd.Series) -> float | None:
    mean = values.mean()
    return None if pd.isna(mean) else round(float(mean), 2)


# Résume une collecte en une ligne d'indicateurs.
def compute_kpis(df: pd.DataFrame) -> dict[str, Any]:
    return {
        "snapshot_at": df["snapshot_at"].iloc[0],
        "total_vehicles": len(df),
        "available_vehicles": int(df["is_available"].sum()),
        "disabled_vehicles": int(df["is_disabled"].sum()),
        "reserved_vehicles": int(df["is_reserved"].sum()),
        "critical_vehicles": int((df["battery_level"] == "critical").sum()),
        "stale_vehicles": int(df["is_stale"].sum()),
        "avg_battery_percent": _average(df["battery_percent"]),
        "avg_range_km": _average(df["range_km"]),
    }


# Calcule les indicateurs de la dernière collecte Silver et les enregistre.
def process_latest(directory: Path) -> dict[str, Any] | None:
    files = sorted((directory / "silver" / "vehicles").glob("*.parquet"))
    if not files:
        return None
    df = pd.read_parquet(files[-1])
    if df.empty:
        return None
    kpis = compute_kpis(df)
    folder = directory / "gold" / "kpis"
    folder.mkdir(parents=True, exist_ok=True)
    pd.DataFrame([kpis]).to_parquet(folder / files[-1].name, index=False)
    return kpis


# Lance le calcul puis le chargement dans les bases.
def main() -> int:
    setup_logging()
    kpis = process_latest(DATA_DIR)
    if kpis is None:
        logger.error("Aucune donnée Silver exploitable")
        return 1
    for name, value in kpis.items():
        logger.info("%s : %s", name, value)
    try:
        load_kpis(kpis)
    except LoadError as exc:
        logger.error("Chargement impossible : %s", exc)
        return 1
    logger.info("Indicateurs chargés dans PostgreSQL et Cassandra")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
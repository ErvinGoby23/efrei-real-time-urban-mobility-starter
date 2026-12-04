from __future__ import annotations
import json
import logging
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from data_pipeline.logs import setup_logging
from starter.api.dott_api import get_vehicles
from starter.api.weather_api import WeatherAPIError, get_current_weather

DATA_DIR = Path(__file__).resolve().parents[1] / "data"
logger = logging.getLogger("data_pipeline.bronze")


# Enregistre les données brutes dans un fichier JSON daté.
def save_raw(directory: Path, source: str, snapshot_at: datetime, payload: Any) -> None:
    folder = directory / "bronze" / source
    folder.mkdir(parents=True, exist_ok=True)
    name = f"{snapshot_at:%Y%m%dT%H%M%S_%fZ}.json"
    (folder / name).write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


# Récupère les véhicules et la météo, puis les sauvegarde.
def ingest(directory: Path, snapshot_at: datetime) -> tuple[list, dict | None]:
    vehicles = get_vehicles()
    save_raw(directory, "vehicles", snapshot_at, vehicles)
    try:
        weather = get_current_weather()
    except WeatherAPIError as exc:
        logger.warning("Météo indisponible : %s", exc)
        return vehicles, None
    save_raw(directory, "weather", snapshot_at, weather)
    return vehicles, weather


# Lance une collecte dans le dossier data et affiche le résultat.
def main() -> None:
    setup_logging()
    vehicles, weather = ingest(DATA_DIR, datetime.now(timezone.utc))
    logger.info("Véhicules : %s | météo : %s", len(vehicles), weather is not None)


if __name__ == "__main__":
    main()
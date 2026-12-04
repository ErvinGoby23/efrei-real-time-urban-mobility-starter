from __future__ import annotations
import argparse
import logging
import time
from datetime import datetime, timezone
from pathlib import Path
from data_pipeline.bronze import DATA_DIR, ingest
from data_pipeline.gold import process_latest as build_kpis
from data_pipeline.load import LoadError, load_kpis, load_latest
from data_pipeline.logs import setup_logging
from data_pipeline.silver import process_latest
from starter.api.dott_api import GBFSError

logger = logging.getLogger("data_pipeline.run")


# Exécute une collecte complète et renvoie 0 si tout a réussi.
def run_once(directory: Path) -> int:
    try:
        ingest(directory, datetime.now(timezone.utc))
    except GBFSError as exc:
        logger.error("Dott indisponible : %s", exc)
        return 1

    count = process_latest(directory)
    if not count:
        logger.error("Aucun véhicule exploitable : bases non modifiées")
        return 1

    try:
        load_latest(directory)
        load_kpis(build_kpis(directory))
    except LoadError as exc:
        logger.error("Chargement impossible : %s", exc)
        return 1

    logger.info("Pipeline terminé : %s véhicules chargés", count)
    return 0


# Lance le pipeline une fois, ou toutes les X secondes avec --interval.
def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pipeline de mobilité urbaine")
    parser.add_argument("--interval", type=int, default=0,
                        help="secondes entre deux collectes (0 : une seule)")
    interval = parser.parse_args(argv).interval
    setup_logging()

    try:
        while True:
            try:
                code = run_once(DATA_DIR)
            except Exception:  # la boucle doit survivre à une panne imprévue
                logger.exception("Erreur imprévue")
                code = 1
            if interval <= 0:
                return code
            time.sleep(interval)
    except KeyboardInterrupt:
        logger.info("Arrêt demandé")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
import logging
from datetime import datetime
from typing import Annotated, Any

import psycopg
from fastapi import FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse

from backend import queries
from backend.database import database_is_up, fetch_all

logger = logging.getLogger("backend")
app = FastAPI(title="Urban Mobility API", version="1.0.0")

Percent = Annotated[float | None, Query(ge=0, le=100)]
Kilometers = Annotated[float | None, Query(ge=0)]


# Répond 503 sans détail technique quand la base est inutilisable.
@app.exception_handler(psycopg.Error)
def database_error(request: Request, error: psycopg.Error) -> JSONResponse:
    logger.error("Erreur PostgreSQL sur %s : %s", request.url.path, error)
    return JSONResponse(status_code=503, content={"detail": "Base de données indisponible"})


# Renvoie la première ligne d'une requête, ou une erreur 404.
def first_row(query: str, params: dict[str, Any] | None, missing: str) -> dict[str, Any]:
    rows = fetch_all(query, params)
    if not rows:
        raise HTTPException(status_code=404, detail=missing)
    return rows[0]


# Vérifie que l'API et sa base répondent (503 si la base est arrêtée).
@app.get("/api/health", tags=["Santé"], summary="État de l'API et de la base")
def health(response: Response) -> dict[str, str]:
    up = database_is_up()
    if not up:
        response.status_code = 503
    return {"status": "ok" if up else "degraded", "database": "up" if up else "down"}


# Liste les véhicules actuels selon les filtres demandés.
@app.get("/api/vehicles", tags=["Véhicules"], summary="Véhicules filtrés")
def vehicles(
    battery_min: Percent = None,
    battery_below: Percent = None,
    range_min: Kilometers = None,
    range_max: Kilometers = None,
    available: bool | None = None,
    vehicle_type: str | None = None,
    limit: Annotated[int, Query(ge=1, le=10000)] = 10000,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[dict[str, Any]]:
    return fetch_all(queries.VEHICLES, {
        "battery_min": battery_min, "battery_below": battery_below,
        "range_min": range_min, "range_max": range_max,
        "available": available, "vehicle_type": vehicle_type,
        "limit": limit, "offset": offset,
    })


# Donne la fiche d'un véhicule.
@app.get("/api/vehicles/{bike_id}", tags=["Véhicules"], summary="Détail d'un véhicule")
def vehicle(bike_id: str) -> dict[str, Any]:
    return first_row(queries.VEHICLE, {"bike_id": bike_id}, "Véhicule introuvable")


# Liste les types de véhicules pour le filtre du dashboard.
@app.get("/api/vehicle-types", tags=["Véhicules"], summary="Types de véhicules")
def vehicle_types() -> list[str]:
    return [row["vehicle_type_id"] for row in fetch_all(queries.VEHICLE_TYPES)]


# Donne les indicateurs de la dernière collecte (avec sa date d'ingestion).
@app.get("/api/kpis", tags=["Indicateurs"], summary="Derniers indicateurs")
def kpis() -> dict[str, Any]:
    return first_row(queries.LATEST_KPIS, None, "Aucune collecte disponible")


# Donne l'évolution des indicateurs sur une période.
@app.get("/api/kpis/history", tags=["Indicateurs"], summary="Historique des indicateurs")
def kpi_history(
    start: datetime | None = None,
    end: datetime | None = None,
    limit: Annotated[int, Query(ge=1, le=5000)] = 2000,
) -> list[dict[str, Any]]:
    if start and end and start.timestamp() > end.timestamp():
        raise HTTPException(status_code=422, detail="start doit précéder end")
    return fetch_all(queries.KPI_HISTORY, {"start": start, "end": end, "limit": limit})


# Donne les répartitions utilisées par les graphiques.
@app.get("/api/distributions", tags=["Indicateurs"], summary="Répartitions pour les graphiques")
def distributions() -> dict[str, list[dict[str, Any]]]:
    return {
        "battery_levels": fetch_all(queries.BATTERY_LEVELS),
        "ranges": fetch_all(queries.RANGES),
        "statuses": fetch_all(queries.STATUSES),
    }


# Donne la dernière météo connue.
@app.get("/api/weather", tags=["Météo"], summary="Météo actuelle à Paris")
def weather() -> dict[str, Any]:
    return first_row(queries.WEATHER, None, "Aucune météo disponible")
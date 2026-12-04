from unittest.mock import MagicMock

import psycopg
import pytest
from fastapi.testclient import TestClient

from backend import database, main, queries

client = TestClient(main.app)


# Remplace la base par des réponses fixes et garde les appels reçus.
def fake_db(monkeypatch, rows):
    mock = MagicMock(return_value=rows)
    monkeypatch.setattr(main, "fetch_all", mock)
    return mock


def test_health_ok(monkeypatch):
    monkeypatch.setattr(main, "database_is_up", lambda: True)
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "up"}


def test_health_when_database_is_down(monkeypatch):
    monkeypatch.setattr(main, "database_is_up", lambda: False)
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["database"] == "down"


def test_database_is_up(monkeypatch):
    monkeypatch.setattr(database.psycopg, "connect", MagicMock())
    assert database.database_is_up() is True


def test_database_is_down(monkeypatch):
    fail = MagicMock(side_effect=psycopg.OperationalError("arrêtée"))
    monkeypatch.setattr(database.psycopg, "connect", fail)
    assert database.database_is_up() is False


def test_vehicles_filters(monkeypatch):
    mock = fake_db(monkeypatch, [{"bike_id": "a"}])
    response = client.get("/api/vehicles?battery_below=20&available=true")
    assert response.json() == [{"bike_id": "a"}]
    params = mock.call_args.args[1]
    assert params["battery_below"] == 20
    assert params["available"] is True
    assert params["range_min"] is None


@pytest.mark.parametrize("query", ["battery_below=150", "range_min=-1", "limit=0"])
def test_vehicles_rejects_bad_filters(query):
    assert client.get(f"/api/vehicles?{query}").status_code == 422


@pytest.mark.parametrize("path", ["/api/vehicles/a", "/api/kpis", "/api/weather"])
def test_single_row(monkeypatch, path):
    fake_db(monkeypatch, [{"id": 1}])
    assert client.get(path).json() == {"id": 1}


@pytest.mark.parametrize("path", ["/api/vehicles/a", "/api/kpis", "/api/weather"])
def test_single_row_missing(monkeypatch, path):
    fake_db(monkeypatch, [])
    assert client.get(path).status_code == 404


def test_vehicle_types(monkeypatch):
    fake_db(monkeypatch, [{"vehicle_type_id": "scooter"}])
    assert client.get("/api/vehicle-types").json() == ["scooter"]


def test_kpi_history_period(monkeypatch):
    mock = fake_db(monkeypatch, [])
    assert client.get("/api/kpis/history?start=2026-12-01T00:00:00Z").json() == []
    assert mock.call_args.args[0] == queries.KPI_HISTORY
    assert mock.call_args.args[1]["end"] is None


def test_kpi_history_rejects_inverted_period():
    response = client.get("/api/kpis/history?start=2026-12-04&end=2026-12-01T00:00:00")
    assert response.status_code == 422


def test_distributions(monkeypatch):
    fake_db(monkeypatch, [])
    body = client.get("/api/distributions").json()
    assert set(body) == {"battery_levels", "ranges", "statuses"}


def test_database_error_returns_503(monkeypatch):
    fail = MagicMock(side_effect=psycopg.OperationalError("secret interne"))
    monkeypatch.setattr(main, "fetch_all", fail)
    response = client.get("/api/kpis")
    assert response.status_code == 503
    assert response.json() == {"detail": "Base de données indisponible"}
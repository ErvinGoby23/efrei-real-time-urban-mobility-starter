from datetime import date
from unittest.mock import MagicMock

import pytest
import requests
from streamlit.testing.v1 import AppTest

from frontend import api_client, filters, views

VEHICLE = {
    "bike_id": "a", "vehicle_type_id": "scooter", "lat": 48.85, "lon": 2.35,
    "battery_percent": 15.0, "range_km": None, "battery_level": "critical",
    "is_available": True, "is_disabled": False, "is_reserved": False,
    "last_reported": None,
}
KPIS = {
    "snapshot_at": "2026-12-04T13:00:00Z", "total_vehicles": 10,
    "available_vehicles": 8, "critical_vehicles": 2, "disabled_vehicles": 1,
    "reserved_vehicles": 1, "avg_battery_percent": 55.5, "avg_range_km": None,
}
FULL = {
    "/api/vehicle-types": ["scooter"],
    "/api/kpis": KPIS,
    "/api/vehicles": [VEHICLE],
    "/api/distributions": {
        "battery_levels": [{"label": "critical", "count": 1}],
        "ranges": [{"from_km": 0, "count": 1}],
        "statuses": [{"label": "available", "count": 1}],
    },
    "/api/kpis/history": [KPIS],
}
EMPTY = {
    **FULL,
    "/api/vehicles": [],
    "/api/distributions": {"battery_levels": [], "ranges": [], "statuses": []},
    "/api/kpis/history": [],
}


# Lance la page Streamlit avec des réponses d'API fixes.
def run_page(monkeypatch, answers):
    monkeypatch.setattr(api_client, "get", lambda path, params=None: answers[path])

    def script():
        from frontend.app import main

        main()

    return AppTest.from_function(script).run(timeout=30)


def test_client_returns_json(monkeypatch):
    response = MagicMock()
    response.json.return_value = {"ok": True}
    monkeypatch.setattr(api_client.requests, "get", MagicMock(return_value=response))
    assert api_client.get("/api/kpis") == {"ok": True}


def test_client_error(monkeypatch):
    fail = MagicMock(side_effect=requests.ConnectionError())
    monkeypatch.setattr(api_client.requests, "get", fail)
    with pytest.raises(api_client.ApiError):
        api_client.get("/api/kpis")


def test_no_filter_by_default():
    assert filters.vehicle_params(False, 100, (0, 150), "Tous", "Tous") == {}


def test_all_filters():
    params = filters.vehicle_params(False, 50, (5, 40), "Disponibles", "scooter")
    assert params == {"battery_below": 50, "range_min": 5, "range_max": 40,
                      "available": True, "vehicle_type": "scooter"}


def test_critical_shortcut():
    params = filters.vehicle_params(True, 100, (0, 150), "Tous", "Tous")
    assert params == {"battery_below": 20}


def test_period_covers_the_last_day():
    period = filters.period_params((date(2026, 12, 1), date(2026, 12, 4)))
    assert period["start"].startswith("2026-12-01T00:00:00")
    assert period["end"].startswith("2026-12-05T00:00:00")


def test_map_colors():
    layer = views.vehicle_map([VEHICLE]).layers[0]
    assert layer.data[0]["color"] == views.COLORS["critical"]


def test_detail_card():
    def script():
        from frontend.views import show_detail
        from tests.test_dashboard import VEHICLE

        show_detail(VEHICLE)

    page = AppTest.from_function(script).run(timeout=30)
    assert page.subheader[0].value == "Véhicule a"


def test_page(monkeypatch):
    page = run_page(monkeypatch, FULL)
    assert not page.exception and not page.error
    values = {metric.label: metric.value for metric in page.metric}
    assert values["Véhicules"] == "10"
    assert values["Autonomie moyenne"] == "n/d"
    assert any("14:00:00" in item.value for item in page.caption)


def test_page_without_data(monkeypatch):
    page = run_page(monkeypatch, EMPTY)
    assert not page.exception
    assert len(page.info) == 5


def test_page_shows_api_error(monkeypatch):
    fail = MagicMock(side_effect=api_client.ApiError("panne"))
    monkeypatch.setattr(api_client, "get", fail)

    def script():
        from frontend.app import main

        main()

    assert AppTest.from_function(script).run(timeout=30).error[0].value == "panne"
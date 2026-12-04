from data_pipeline import run
from starter.api.dott_api import GBFSError


def test_main_prints_summary(monkeypatch, capsys):
    raw = [{"bike_id": "b1", "lat": 48.85, "lon": 2.35,
            "current_fuel_percent": 0.5, "is_disabled": False,
            "is_reserved": False}]
    monkeypatch.setattr(run, "get_vehicles", lambda: raw)

    assert run.main() == 0
    assert "Reçus : 1 | conservés : 1" in capsys.readouterr().out


def test_main_reports_api_error(monkeypatch, capsys):
    def fail():
        raise GBFSError("indisponible")

    monkeypatch.setattr(run, "get_vehicles", fail)

    assert run.main() == 1
    assert "indisponible" in capsys.readouterr().out
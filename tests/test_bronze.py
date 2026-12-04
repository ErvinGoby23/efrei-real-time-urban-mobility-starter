import json
from datetime import datetime, timezone
from data_pipeline import bronze
from starter.api.weather_api import WeatherAPIError

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)


def test_ingest_saves_raw_data(monkeypatch, tmp_path):
    monkeypatch.setattr(bronze, "get_vehicles", lambda: [{"bike_id": "b1"}])
    monkeypatch.setattr(bronze, "get_current_weather", lambda: {"current": {}})

    vehicles, weather = bronze.ingest(tmp_path, NOW)

    saved = next((tmp_path / "bronze" / "vehicles").iterdir())
    assert json.loads(saved.read_text(encoding="utf-8")) == vehicles
    assert weather == {"current": {}}
    assert list((tmp_path / "bronze" / "weather").iterdir())


def test_ingest_without_weather(monkeypatch, tmp_path):
    def fail():
        raise WeatherAPIError("indisponible")

    monkeypatch.setattr(bronze, "get_vehicles", lambda: [])
    monkeypatch.setattr(bronze, "get_current_weather", fail)

    assert bronze.ingest(tmp_path, NOW) == ([], None)
    assert not (tmp_path / "bronze" / "weather").exists()


def test_main_writes_into_data_dir(monkeypatch, tmp_path):
    monkeypatch.setattr(bronze, "DATA_DIR", tmp_path)
    monkeypatch.setattr(bronze, "get_vehicles", lambda: [])
    monkeypatch.setattr(bronze, "get_current_weather", lambda: {})

    bronze.main()

    assert list((tmp_path / "bronze" / "vehicles").iterdir())
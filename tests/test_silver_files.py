import json
from datetime import datetime, timezone
from data_pipeline import silver
from data_pipeline.load import LoadError

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)
NAME = "20261204T090000_000000Z.json"
VEHICLE = {"bike_id": "b1", "lat": 48.85, "lon": 2.35}
WEATHER = {"current": {"time": "2026-12-04T10:00", "temperature_2m": 8.5,
                       "relative_humidity_2m": 150}}


def write_bronze(directory, source, payload):
    folder = directory / "bronze" / source
    folder.mkdir(parents=True)
    (folder / NAME).write_text(json.dumps(payload), encoding="utf-8")


def test_weather_is_cleaned():
    clean = silver.transform_weather(WEATHER, NOW)
    assert clean["temperature_c"] == 8.5
    assert clean["humidity_percent"] is None
    assert clean["wind_speed_kmh"] is None
    assert clean["observed_at"] == "2026-12-04T09:00:00+00:00"


def test_weather_without_time():
    assert silver.transform_weather({}, NOW)["observed_at"] is None


def test_process_latest_writes_silver(tmp_path):
    write_bronze(tmp_path, "vehicles", [VEHICLE])
    write_bronze(tmp_path, "weather", WEATHER)

    assert silver.process_latest(tmp_path) == 1
    assert list((tmp_path / "silver" / "vehicles").glob("*.parquet"))
    assert list((tmp_path / "silver" / "weather").glob("*.parquet"))


def test_main_without_bronze(monkeypatch, tmp_path):
    monkeypatch.setattr(silver, "DATA_DIR", tmp_path)
    assert silver.main() == 1


def test_main_with_bronze(monkeypatch, tmp_path):
    write_bronze(tmp_path, "vehicles", [VEHICLE])
    monkeypatch.setattr(silver, "DATA_DIR", tmp_path)
    loaded = []
    monkeypatch.setattr(silver, "load_latest", loaded.append)

    assert silver.main() == 0
    assert loaded == [tmp_path]


def test_main_when_database_is_down(monkeypatch, tmp_path):
    def fail(directory):
        raise LoadError("base arrêtée")

    write_bronze(tmp_path, "vehicles", [VEHICLE])
    monkeypatch.setattr(silver, "DATA_DIR", tmp_path)
    monkeypatch.setattr(silver, "load_latest", fail)

    assert silver.main() == 1

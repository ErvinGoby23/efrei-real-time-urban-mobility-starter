from datetime import datetime, timezone
import pandas as pd
from data_pipeline import gold
from data_pipeline.load import LoadError
from data_pipeline.silver import save_parquet, transform_vehicles

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)


def vehicle(bike_id, **changes):
    base = {"bike_id": bike_id, "lat": 48.85, "lon": 2.35,
            "current_fuel_percent": 0.5, "current_range_meters": 10000,
            "is_disabled": False, "is_reserved": False}
    return {**base, **changes}


def fleet():
    return transform_vehicles([
        vehicle("a"),
        vehicle("b", current_fuel_percent=0.1, is_disabled=True),
        vehicle("c", current_fuel_percent=None, is_reserved=True),
    ], NOW)


def test_kpis():
    kpis = gold.compute_kpis(fleet())
    assert kpis["total_vehicles"] == 3
    assert kpis["available_vehicles"] == 1
    assert kpis["disabled_vehicles"] == 1
    assert kpis["reserved_vehicles"] == 1
    assert kpis["critical_vehicles"] == 1
    assert kpis["avg_battery_percent"] == 30.0
    assert kpis["avg_range_km"] == 10.0


def test_unknown_battery_gives_no_average():
    df = transform_vehicles([vehicle("a", current_fuel_percent=None)], NOW)
    assert gold.compute_kpis(df)["avg_battery_percent"] is None


def test_process_latest_writes_gold(tmp_path):
    save_parquet(fleet(), tmp_path, "vehicles", "snapshot")

    kpis = gold.process_latest(tmp_path)

    saved = pd.read_parquet(tmp_path / "gold" / "kpis" / "snapshot.parquet")
    assert saved.loc[0, "total_vehicles"] == kpis["total_vehicles"] == 3


def test_empty_silver_gives_nothing(tmp_path):
    assert gold.process_latest(tmp_path) is None
    save_parquet(fleet().iloc[0:0], tmp_path, "vehicles", "vide")
    assert gold.process_latest(tmp_path) is None


def test_main(monkeypatch, tmp_path):
    loaded = []
    monkeypatch.setattr(gold, "DATA_DIR", tmp_path)
    monkeypatch.setattr(gold, "load_kpis", loaded.append)
    assert gold.main() == 1
    save_parquet(fleet(), tmp_path, "vehicles", "snapshot")
    assert gold.main() == 0
    assert loaded[0]["total_vehicles"] == 3


def test_main_when_database_is_down(monkeypatch, tmp_path):
    def fail(kpis):
        raise LoadError("arrêtée")

    monkeypatch.setattr(gold, "DATA_DIR", tmp_path)
    monkeypatch.setattr(gold, "load_kpis", fail)
    save_parquet(fleet(), tmp_path, "vehicles", "snapshot")
    assert gold.main() == 1

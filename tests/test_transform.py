from datetime import datetime, timezone

import pytest

from data_pipeline.transform import OUTPUT_COLUMNS, battery_level, transform_vehicles

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)
TS = int(NOW.timestamp()) - 60


def vehicle(**changes):
    base = {
        "bike_id": "b1", "vehicle_type_id": "dott_bicycle",
        "lat": 48.8566, "lon": 2.3522, "current_fuel_percent": 0.75,
        "current_range_meters": 14500, "is_disabled": False,
        "is_reserved": False, "last_reported": TS,
    }
    return {**base, **changes}


def one(**changes):
    return transform_vehicles([vehicle(**changes)], NOW).iloc[0]


def test_units_are_normalised():
    row = one()
    assert row["battery_percent"] == 75.0
    assert row["range_km"] == 14.5
    assert row["is_available"]


@pytest.mark.parametrize("changes", [
    {"bike_id": None}, {"bike_id": "  "}, {"lat": None},
    {"lat": 0.0}, {"lon": "abc"},
])
def test_unusable_rows_are_dropped(changes):
    assert transform_vehicles([vehicle(**changes)], NOW).empty


@pytest.mark.parametrize("fuel", [None, -0.1, 1.5, "abc"])
def test_invalid_battery_is_unknown(fuel):
    row = one(current_fuel_percent=fuel)
    assert row.isna()["battery_percent"]
    assert row["battery_level"] == "unknown"


def test_negative_range_is_unknown():
    assert one(current_range_meters=-1).isna()["range_km"]


@pytest.mark.parametrize("ts", [None, -5, TS + 86400])
def test_invalid_date_is_empty(ts):
    assert one(last_reported=ts).isna()["last_reported"]


@pytest.mark.parametrize("changes", [
    {"is_disabled": True}, {"is_reserved": True}, {"is_disabled": None},
])
def test_unavailable(changes):
    assert not one(**changes)["is_available"]


def test_duplicates_keep_latest():
    raw = [vehicle(current_fuel_percent=0.9),
           vehicle(current_fuel_percent=0.1, last_reported=TS - 500)]
    df = transform_vehicles(raw, NOW)
    assert len(df) == 1
    assert df.iloc[0]["battery_percent"] == 90.0


@pytest.mark.parametrize("percent, expected", [
    (0, "critical"), (19.9, "critical"), (20, "low"),
    (39.9, "low"), (40, "ok"), (float("nan"), "unknown"),
])
def test_battery_thresholds(percent, expected):
    assert battery_level(percent) == expected


@pytest.mark.parametrize("raw", [[], ["pas un véhicule"], [{}]])
def test_empty_input_keeps_schema(raw):
    df = transform_vehicles(raw, NOW)
    assert df.empty
    assert list(df.columns) == OUTPUT_COLUMNS


def test_range_above_cap_is_unknown():
    assert one(current_range_meters=900_000).isna()["range_km"]


@pytest.mark.parametrize("ts, stale", [
    (TS, False), (TS - 2 * 86400, True), (None, True),
])
def test_freshness(ts, stale):
    assert bool(one(last_reported=ts)["is_stale"]) is stale

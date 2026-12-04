import json
from datetime import datetime, timezone
from unittest.mock import MagicMock
import psycopg
import pytest
from cassandra.cluster import NoHostAvailable
from data_pipeline import load, silver

NOW = datetime(2026, 12, 4, 9, 0, tzinfo=timezone.utc)
NAME = "20261204T090000_000000Z.json"


@pytest.fixture
def silver_dir(tmp_path):
    for source, payload in (
        ("vehicles", [{"bike_id": "001", "lat": 48.85, "lon": 2.35}]),
        ("weather", {"current": {"time": "2026-12-04T10:00"}}),
    ):
        folder = tmp_path / "bronze" / source
        folder.mkdir(parents=True)
        (folder / NAME).write_text(json.dumps(payload), encoding="utf-8")
    silver.process_latest(tmp_path)
    return tmp_path


def test_read_latest_keeps_types(silver_dir):
    df, weather = load.read_latest(silver_dir)
    row = load.to_rows(df)[0]
    assert row["bike_id"] == "001"
    assert row["battery_percent"] is None
    assert row["last_reported"] is None
    assert row["snapshot_at"] == NOW
    assert weather["observed_at"] == NOW


def test_read_latest_without_weather(silver_dir):
    next((silver_dir / "silver" / "weather").iterdir()).unlink()
    assert load.read_latest(silver_dir)[1] is None


def test_read_latest_without_data(tmp_path):
    with pytest.raises(load.LoadError):
        load.read_latest(tmp_path)


def test_load_postgres_replaces_current_state(silver_dir):
    df, weather = load.read_latest(silver_dir)
    connection = MagicMock()
    cursor = connection.cursor.return_value.__enter__.return_value

    load.load_postgres(connection, load.to_rows(df), weather)

    queries = [call.args[0] for call in cursor.execute.call_args_list]
    assert "DELETE FROM vehicles_current" in queries
    assert cursor.executemany.call_count == 1


def test_load_cassandra_adds_history(monkeypatch, silver_dir):
    df, weather = load.read_latest(silver_dir)
    session, inserted = MagicMock(), []
    monkeypatch.setattr(
        load, "execute_concurrent_with_args",
        lambda s, query, values, concurrency: inserted.extend(values),
    )

    load.load_cassandra(session, load.to_rows(df), weather)

    assert len(inserted) == 1
    assert session.prepare.call_count == 2


def test_load_latest_needs_password(monkeypatch, tmp_path):
    monkeypatch.setattr(load, "load_dotenv", lambda path: None)
    monkeypatch.delenv("APP_DB_PASSWORD", raising=False)
    with pytest.raises(load.LoadError):
        load.load_latest(tmp_path)


@pytest.fixture
def fake_databases(monkeypatch):
    monkeypatch.setattr(load, "load_dotenv", lambda path: None)
    monkeypatch.setenv("APP_DB_PASSWORD", "valeur-de-test")
    postgres, cluster = MagicMock(), MagicMock()
    monkeypatch.setattr(load.psycopg, "connect", postgres)
    monkeypatch.setattr(load, "Cluster", cluster)
    monkeypatch.setattr(load, "execute_concurrent_with_args", MagicMock())
    return postgres, cluster


def test_load_latest_fills_both_databases(fake_databases, silver_dir):
    postgres, cluster = fake_databases
    load.load_latest(silver_dir)
    assert postgres.called
    cluster.return_value.shutdown.assert_called_once()


def test_postgres_down(fake_databases, silver_dir):
    fake_databases[0].side_effect = psycopg.OperationalError("arrêtée")
    with pytest.raises(load.LoadError):
        load.load_latest(silver_dir)


def test_cassandra_down(fake_databases, silver_dir):
    cluster = fake_databases[1].return_value
    cluster.connect.side_effect = NoHostAvailable("arrêtée", {})
    with pytest.raises(load.LoadError):
        load.load_latest(silver_dir)


def test_load_kpis_writes_both_histories(fake_databases):
    postgres, cluster = fake_databases
    kpis = {"snapshot_at": NOW, "total_vehicles": 1, "avg_range_km": None}

    load.load_kpis(kpis)

    connection = postgres.return_value.__enter__.return_value
    cursor = connection.cursor.return_value.__enter__.return_value
    assert "kpi_history" in cursor.execute.call_args.args[0]
    session = cluster.return_value.connect.return_value
    assert "kpi_by_day" in session.prepare.call_args.args[0]
    assert session.execute.call_args.args[1][0] == NOW.date()

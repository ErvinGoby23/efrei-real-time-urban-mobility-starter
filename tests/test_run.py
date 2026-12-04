import pytest
from data_pipeline import run
from data_pipeline.load import LoadError
from starter.api.dott_api import GBFSError


def raise_(error):
    def fail(*_):
        raise error

    return fail


@pytest.fixture
def pipeline(monkeypatch):
    monkeypatch.setattr(run, "ingest", lambda directory, at: None)
    monkeypatch.setattr(run, "process_latest", lambda directory: 3)
    monkeypatch.setattr(run, "load_latest", lambda directory: None)
    monkeypatch.setattr(run, "build_kpis", lambda directory: {})
    monkeypatch.setattr(run, "load_kpis", lambda kpis: None)
    return monkeypatch


def test_full_run(pipeline, caplog):
    caplog.set_level("INFO")
    assert run.main([]) == 0
    assert "3 véhicules chargés" in caplog.text


@pytest.mark.parametrize("step, error, message", [
    ("ingest", GBFSError("panne"), "Dott indisponible"),
    ("load_latest", LoadError("arrêtée"), "Chargement impossible"),
    ("process_latest", ValueError("imprévu"), "Erreur imprévue"),
])
def test_failures_are_reported(pipeline, caplog, step, error, message):
    pipeline.setattr(run, step, raise_(error))
    assert run.main([]) == 1
    assert message in caplog.text


def test_empty_feed_keeps_databases(pipeline):
    loaded = []
    pipeline.setattr(run, "process_latest", lambda directory: 0)
    pipeline.setattr(run, "load_latest", loaded.append)
    assert run.main([]) == 1
    assert loaded == []


def test_interval_repeats_until_stopped(pipeline):
    waits = []

    def sleep(seconds):
        waits.append(seconds)
        if len(waits) == 2:
            raise KeyboardInterrupt

    pipeline.setattr(run.time, "sleep", sleep)
    assert run.main(["--interval", "300"]) == 0
    assert waits == [300, 300]
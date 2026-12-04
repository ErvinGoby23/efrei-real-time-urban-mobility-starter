import logging

from data_pipeline import logs


def test_setup_logging_uses_log_level(monkeypatch):
    options = {}
    monkeypatch.setenv("LOG_LEVEL", "debug")
    monkeypatch.setattr(logs.logging, "basicConfig", lambda **kw: options.update(kw))

    logs.setup_logging()

    assert options["level"] == "DEBUG"
    assert logging.getLogger("cassandra").level == logging.WARNING

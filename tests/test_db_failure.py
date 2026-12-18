"""Недоступная БД не должна блокировать выдачу предсказаний."""

import logging

from nids.db import log_prediction


def test_prediction_survives_unreachable_database(client, normal_connection, monkeypatch, caplog):
    monkeypatch.setenv("DATABASE_URL", "postgresql://nids:test-password@127.0.0.1:1/nids")
    with caplog.at_level(logging.WARNING, logger="nids.db"):
        response = client.post("/predict", json=normal_connection)
    assert response.status_code == 200
    assert response.json()["prediction"] in {"normal", "attack"}
    assert "prediction_log_unavailable" in caplog.text
    assert "test-password" not in caplog.text


def test_database_is_optional(monkeypatch):
    monkeypatch.delenv("DATABASE_URL", raising=False)
    assert log_prediction({}, {}, 0) is False

"""Необязательный журнал предсказаний PostgreSQL; отказ БД не отменяет ответ API."""

from __future__ import annotations

import logging
import os
from typing import Any

import psycopg
from psycopg.types.json import Jsonb

logger = logging.getLogger(__name__)


def log_prediction(features: dict[str, Any], result: dict[str, Any], elapsed_ms: float) -> bool:
    """Записать предсказание; при отсутствии настройки или отказе вернуть False."""
    url = os.getenv("DATABASE_URL")
    if not url:
        return False
    try:
        with psycopg.connect(url, connect_timeout=1) as connection:
            connection.execute(
                """INSERT INTO predictions
                   (model_version, protocol_type, service, flag, duration,
                    features, prediction, probability, response_ms)
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
                (
                    result["model_version"], features["protocol_type"], features["service"],
                    features["flag"], features["duration"], Jsonb(features),
                    result["prediction"], result["probability"], elapsed_ms,
                ),
            )
        return True
    except psycopg.Error as error:
        # Do not log the connection URL or credentials, including driver error details.
        logger.warning("prediction_log_unavailable: %s", type(error).__name__)
        return False

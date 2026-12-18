"""Применить ещё не выполненные SQL-миграции с блокировкой для нескольких API."""

from __future__ import annotations

import os
from pathlib import Path

import psycopg


def migrate(directory: Path, url: str) -> list[str]:
    """В одной транзакции применить новые файлы; при ошибке откатить весь набор."""
    files = sorted(directory.glob("[0-9][0-9][0-9]_*.sql"))
    if not files:
        raise FileNotFoundError(f"SQL migrations not found: {directory}")
    applied = []
    with psycopg.connect(url, connect_timeout=5) as connection:
        connection.execute("SELECT pg_advisory_xact_lock(1575594)")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS schema_migrations (
                name TEXT PRIMARY KEY,
                applied_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP
            )"""
        )
        known = {row[0] for row in connection.execute("SELECT name FROM schema_migrations")}
        for path in files:
            if path.name in known:
                continue
            connection.execute(path.read_text(encoding="utf-8-sig"))
            connection.execute("INSERT INTO schema_migrations(name) VALUES (%s)", (path.name,))
            applied.append(path.name)
    return applied


def main() -> None:
    """Прочитать DATABASE_URL и MIGRATIONS_DIR; напечатать имена применённых файлов."""
    url = os.environ.get("DATABASE_URL")
    if not url:
        raise SystemExit("DATABASE_URL must be set for migration")
    files = migrate(Path(os.getenv("MIGRATIONS_DIR", "migrations")), url)
    print("Applied migrations: " + (", ".join(files) or "none (schema is current)"))


if __name__ == "__main__":
    main()

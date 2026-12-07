"""
Prediction history in SQLite.

SQLite is plenty for a single-instance demo. For anything shared, swap this
module for Postgres or similar - the rest of the API only calls the two
functions below.
"""

from __future__ import annotations

import json
import os
import sqlite3
from contextlib import contextmanager
from datetime import UTC, datetime
from pathlib import Path

from src.config import ARTIFACTS_DIR

_SCHEMA = """
CREATE TABLE IF NOT EXISTS predictions (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    ts          TEXT    NOT NULL,
    payload     TEXT    NOT NULL,
    probability REAL    NOT NULL,
    alert       INTEGER NOT NULL,
    risk_level  TEXT    NOT NULL,
    result      TEXT    NOT NULL
)
"""


def _db_path() -> Path:
    return Path(os.getenv("DB_PATH", ARTIFACTS_DIR / "history.db"))


@contextmanager
def _connect():
    path = _db_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=10)
    try:
        connection.execute(_SCHEMA)
        yield connection
        connection.commit()
    finally:
        connection.close()


def save_predictions(payloads: list[dict], results: list[dict]) -> None:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    rows = [
        (now, json.dumps(p), r["probability"], int(r["alert"]), r["risk_level"], json.dumps(r))
        for p, r in zip(payloads, results, strict=True)
    ]
    with _connect() as connection:
        connection.executemany(
            "INSERT INTO predictions (ts, payload, probability, alert, risk_level, result) VALUES (?, ?, ?, ?, ?, ?)",
            rows,
        )


def load_history(limit: int = 1000) -> list[dict]:
    with _connect() as connection:
        rows = connection.execute(
            "SELECT ts, payload, result FROM predictions ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
    return [{"timestamp": ts, **json.loads(payload), **json.loads(result)} for ts, payload, result in rows]

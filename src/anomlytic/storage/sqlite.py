"""SQLite persistence for samples and anomaly events."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Any

from anomlytic.models import Anomaly, MetricSample


class SQLiteStore:
    """Small local store; each operation uses its own short-lived connection."""

    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        Path(self.path).expanduser().resolve().parent.mkdir(parents=True, exist_ok=True)
        self._initialise()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.path, timeout=10)
        connection.row_factory = sqlite3.Row
        return connection

    def _initialise(self) -> None:
        with self._connect() as db:
            db.execute("PRAGMA journal_mode=WAL")
            db.execute("""CREATE TABLE IF NOT EXISTS samples (
                id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, host TEXT NOT NULL,
                metrics_json TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_samples_host_time ON samples(host, timestamp)")
            db.execute("""CREATE TABLE IF NOT EXISTS anomalies (
                id INTEGER PRIMARY KEY, timestamp TEXT NOT NULL, host TEXT NOT NULL,
                detector TEXT NOT NULL, score REAL NOT NULL, severity TEXT NOT NULL,
                summary TEXT NOT NULL, evidence_json TEXT NOT NULL)""")
            db.execute("CREATE INDEX IF NOT EXISTS idx_anomalies_time ON anomalies(timestamp)")
            db.execute("CREATE INDEX IF NOT EXISTS idx_anomalies_host_time ON anomalies(host, timestamp)")

    def add_sample(self, sample: MetricSample) -> int:
        with self._connect() as db:
            cursor = db.execute(
                "INSERT INTO samples(timestamp,host,metrics_json) VALUES(?,?,?)",
                (sample.timestamp.isoformat(), sample.host, json.dumps(sample.metrics)),
            )
            return int(cursor.lastrowid)

    def add_anomaly(self, anomaly: Anomaly) -> int:
        with self._connect() as db:
            cursor = db.execute(
                """INSERT INTO anomalies
                (timestamp,host,detector,score,severity,summary,evidence_json)
                VALUES(?,?,?,?,?,?,?)""",
                (
                    anomaly.timestamp.isoformat(), anomaly.host, anomaly.detector,
                    anomaly.score, anomaly.severity, anomaly.summary,
                    json.dumps(anomaly.evidence),
                ),
            )
            return int(cursor.lastrowid)

    def recent_samples(self, limit: int = 200, host: str | None = None) -> list[dict[str, Any]]:
        query = "SELECT * FROM samples"
        params: list[Any] = []
        if host:
            query += " WHERE host = ?"
            params.append(host)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 5000)))
        with self._connect() as db:
            rows = db.execute(query, params).fetchall()
        return [
            {"timestamp": row["timestamp"], "host": row["host"],
             **json.loads(row["metrics_json"])}
            for row in reversed(rows)
        ]

    def recent_anomalies(
        self, limit: int = 100, host: str | None = None
    ) -> list[dict[str, Any]]:
        query = "SELECT * FROM anomalies"
        params: list[Any] = []
        if host:
            query += " WHERE host = ?"
            params.append(host)
        query += " ORDER BY id DESC LIMIT ?"
        params.append(max(1, min(int(limit), 1000)))
        with self._connect() as db:
            rows = db.execute(query, params).fetchall()
        return [
            {
                "id": row["id"], "timestamp": row["timestamp"], "host": row["host"],
                "detector": row["detector"], "score": row["score"],
                "severity": row["severity"], "summary": row["summary"],
                "evidence": json.loads(row["evidence_json"]),
            }
            for row in rows
        ]

    def hosts(self) -> list[str]:
        with self._connect() as db:
            rows = db.execute("SELECT DISTINCT host FROM samples ORDER BY host").fetchall()
        return [row["host"] for row in rows]

    def prune_before(self, cutoff: datetime, dry_run: bool = False) -> dict[str, int]:
        """Delete records older than cutoff, or report counts without deleting."""
        cutoff_value = cutoff.isoformat()
        with self._connect() as db:
            sample_count = db.execute(
                "SELECT COUNT(*) FROM samples WHERE julianday(timestamp) < julianday(?)",
                (cutoff_value,),
            ).fetchone()[0]
            anomaly_count = db.execute(
                "SELECT COUNT(*) FROM anomalies WHERE julianday(timestamp) < julianday(?)",
                (cutoff_value,),
            ).fetchone()[0]
            if not dry_run:
                db.execute(
                    "DELETE FROM samples WHERE julianday(timestamp) < julianday(?)",
                    (cutoff_value,),
                )
                db.execute(
                    "DELETE FROM anomalies WHERE julianday(timestamp) < julianday(?)",
                    (cutoff_value,),
                )
        return {"samples": int(sample_count), "anomalies": int(anomaly_count)}

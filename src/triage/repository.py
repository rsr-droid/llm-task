"""SQLite storage for triage results."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from triage.models import TriageResult

SCHEMA = """
CREATE TABLE IF NOT EXISTS triage_results (
    message_id TEXT PRIMARY KEY,
    status TEXT NOT NULL,
    category TEXT,
    urgency TEXT,
    account_id TEXT,
    summary TEXT NOT NULL DEFAULT '',
    needs_escalation INTEGER NOT NULL DEFAULT 0,
    review_reason TEXT,
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
)
"""


class TriageRepository:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self._conn = sqlite3.connect(str(db_path))
        self._conn.row_factory = sqlite3.Row
        self._conn.execute(SCHEMA)

    @property
    def connection(self) -> sqlite3.Connection:
        """The underlying SQLite connection, for reporting queries."""
        return self._conn

    def save(self, result: TriageResult) -> None:
        self._conn.execute(
            """
            INSERT INTO triage_results
                (message_id, status, category, urgency, account_id, summary, needs_escalation, review_reason)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(message_id) DO UPDATE SET
                status = excluded.status,
                category = excluded.category,
                urgency = excluded.urgency,
                account_id = excluded.account_id,
                summary = excluded.summary,
                needs_escalation = excluded.needs_escalation,
                review_reason = excluded.review_reason
            """,
            (
                result.message_id,
                result.status,
                result.category,
                result.urgency,
                result.account_id,
                result.summary,
                int(result.needs_escalation),
                result.review_reason,
            ),
        )
        self._conn.commit()

    def get(self, message_id: str) -> TriageResult | None:
        row = self._conn.execute("SELECT * FROM triage_results WHERE message_id = ?", (message_id,)).fetchone()
        return self._to_result(row) if row else None

    def all(self) -> list[TriageResult]:
        rows = self._conn.execute("SELECT * FROM triage_results ORDER BY message_id").fetchall()
        return [self._to_result(row) for row in rows]

    @staticmethod
    def _to_result(row: sqlite3.Row) -> TriageResult:
        return TriageResult(
            message_id=row["message_id"],
            status=row["status"],
            category=row["category"],
            urgency=row["urgency"],
            account_id=row["account_id"],
            summary=row["summary"],
            needs_escalation=bool(row["needs_escalation"]),
            review_reason=row["review_reason"],
        )

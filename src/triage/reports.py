"""SQL reports over stored triage results (Task 16).

Every function takes the SQLite connection from TriageRepository.connection and only reads.
"""

from __future__ import annotations

import sqlite3

from triage.bank import BankData

ACCOUNTS_SCHEMA = """
CREATE TABLE IF NOT EXISTS accounts (
    account_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    plan TEXT NOT NULL,
    vulnerable INTEGER NOT NULL
)
"""


def load_accounts(conn: sqlite3.Connection, bank: BankData) -> None:
    """Copy the bank's accounts into an `accounts` table so reports can join on them."""
    conn.execute(ACCOUNTS_SCHEMA)
    conn.executemany(
        "INSERT OR REPLACE INTO accounts (account_id, name, plan, vulnerable) VALUES (?, ?, ?, ?)",
        [(account_id, a["name"], a["plan"], int(a["vulnerable"])) for account_id, a in bank.accounts.items()],
    )
    conn.commit()


def category_counts(conn: sqlite3.Connection) -> list[tuple[str, int]]:
    """(category, count) for triaged results, most common first, ties by category name."""
    # >>> TASK 16
    rows = conn.execute("""
        SELECT category, COUNT(*) AS n
        FROM triage_results
        WHERE status = 'triaged'
        GROUP BY category
        ORDER BY n DESC, category ASC
        """).fetchall()
    return [(row[0], row[1]) for row in rows]
    # <<< TASK 16


def escalation_rate(conn: sqlite3.Connection) -> float:
    """Share of triaged results flagged for escalation; 0.0 when there are none."""
    # >>> TASK 16
    row = conn.execute(
        "SELECT COALESCE(AVG(needs_escalation), 0.0) FROM triage_results WHERE status = 'triaged'"
    ).fetchone()
    return float(row[0])
    # <<< TASK 16


def escalations_by_plan(conn: sqlite3.Connection) -> list[tuple[str, int, int]]:
    """(plan, messages, escalated) for every plan in `accounts`, including plans with no messages."""
    # >>> TASK 16
    rows = conn.execute("""
        SELECT a.plan,
               COUNT(t.message_id) AS messages,
               COALESCE(SUM(t.needs_escalation), 0) AS escalated
        FROM accounts AS a
        LEFT JOIN triage_results AS t
               ON t.account_id = a.account_id AND t.status = 'triaged'
        GROUP BY a.plan
        ORDER BY a.plan
        """).fetchall()
    return [(row[0], row[1], row[2]) for row in rows]
    # <<< TASK 16


def review_queue(conn: sqlite3.Connection, limit: int = 10) -> list[str]:
    """Message IDs a person should look at: needs_review or flagged for escalation.

    Most urgent first (high, medium, low, then no urgency), ties by message ID.
    """
    # >>> TASK 16
    rows = conn.execute(
        """
        SELECT message_id
        FROM triage_results
        WHERE status = 'needs_review' OR needs_escalation = 1
        ORDER BY CASE urgency WHEN 'high' THEN 0 WHEN 'medium' THEN 1 WHEN 'low' THEN 2 ELSE 3 END,
                 message_id
        LIMIT ?
        """,
        (limit,),
    ).fetchall()
    return [row[0] for row in rows]
    # <<< TASK 16

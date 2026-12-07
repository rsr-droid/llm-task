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
    raise NotImplementedError("Task 16: see TASKS.md")


def escalation_rate(conn: sqlite3.Connection) -> float:
    """Share of triaged results flagged for escalation; 0.0 when there are none."""
    raise NotImplementedError("Task 16: see TASKS.md")


def escalations_by_plan(conn: sqlite3.Connection) -> list[tuple[str, int, int]]:
    """(plan, messages, escalated) for every plan in `accounts`, including plans with no messages."""
    raise NotImplementedError("Task 16: see TASKS.md")


def review_queue(conn: sqlite3.Connection, limit: int = 10) -> list[str]:
    """Message IDs a person should look at: needs_review or flagged for escalation.

    Most urgent first (high, medium, low, then no urgency), ties by message ID.
    """
    raise NotImplementedError("Task 16: see TASKS.md")

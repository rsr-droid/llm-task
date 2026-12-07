"""Loading a messy CSV export of customer messages (Task 17)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

REQUIRED_COLUMNS = ("message_id", "account", "received_at", "body")
DATE_FORMATS = ("%Y-%m-%d %H:%M", "%d/%m/%Y %H:%M", "%d %b %Y")


@dataclass(frozen=True)
class InboxMessage:
    message_id: str
    account_id: str | None
    received_at: datetime
    body: str


@dataclass(frozen=True)
class Rejected:
    row_number: int
    message_id: str
    reason: str


@dataclass
class IngestResult:
    messages: list[InboxMessage] = field(default_factory=list)
    rejected: list[Rejected] = field(default_factory=list)


def normalise_header(name: str) -> str:
    """' Message ID ' -> 'message_id'."""
    raise NotImplementedError("Task 17: see TASKS.md")


def normalise_account(raw: str) -> str | None:
    """'acc-1002', 'ACC 1003', '1004' -> 'ACC-1002' and so on. Anything without exactly four digits -> None."""
    raise NotImplementedError("Task 17: see TASKS.md")


def parse_date(raw: str) -> datetime | None:
    """Parse any of DATE_FORMATS, or return None."""
    raise NotImplementedError("Task 17: see TASKS.md")


def load_inbox(path: Path) -> IngestResult:
    """Read the export, clean every row, and sort out what to keep and what to reject."""
    raise NotImplementedError("Task 17: see TASKS.md")


def to_message_text(message: InboxMessage) -> str:
    """The text the triage step expects: an 'Account:' line when there's an account, then the body."""
    raise NotImplementedError("Task 17: see TASKS.md")

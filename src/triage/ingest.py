"""Loading a messy CSV export of customer messages (Task 17)."""

from __future__ import annotations

import csv
import re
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
    # >>> TASK 17
    return "_".join(name.strip().lower().split())
    # <<< TASK 17


def normalise_account(raw: str) -> str | None:
    """'acc-1002', 'ACC 1003', '1004' -> 'ACC-1002' and so on. Anything without exactly four digits -> None."""
    # >>> TASK 17
    match = re.fullmatch(r"(?:acc)?[\s-]*(\d{4})", raw.strip(), flags=re.IGNORECASE)
    return f"ACC-{match.group(1)}" if match else None
    # <<< TASK 17


def parse_date(raw: str) -> datetime | None:
    """Parse any of DATE_FORMATS, or return None."""
    # >>> TASK 17
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(raw.strip(), fmt)
        except ValueError:
            continue
    return None
    # <<< TASK 17


def load_inbox(path: Path) -> IngestResult:
    """Read the export, clean every row, and sort out what to keep and what to reject."""
    # >>> TASK 17
    result = IngestResult()
    seen_ids: set[str] = set()
    seen_content: set[tuple[str | None, str]] = set()
    with open(path, newline="", encoding="utf-8-sig") as handle:
        reader = csv.DictReader(handle)
        reader.fieldnames = [normalise_header(name) for name in reader.fieldnames or []]
        for column in REQUIRED_COLUMNS:
            if column not in reader.fieldnames:
                raise ValueError(f"Missing column: {column}")
        for row_number, row in enumerate(reader, start=1):
            message_id = (row.get("message_id") or "").strip()

            def reject(reason: str) -> None:
                result.rejected.append(Rejected(row_number, message_id, reason))

            if None in row or any(value is None for value in row.values()):
                reject("bad_row")
                continue
            if not message_id:
                reject("missing_id")
                continue
            if message_id in seen_ids:
                reject("duplicate_id")
                continue
            body = row["body"].strip()
            if not body:
                reject("empty_body")
                continue
            received_at = parse_date(row["received_at"])
            if received_at is None:
                reject("bad_date")
                continue
            account_id = normalise_account(row["account"])
            content_key = (account_id, " ".join(body.lower().split()))
            if content_key in seen_content:
                reject("duplicate_content")
                continue
            seen_ids.add(message_id)
            seen_content.add(content_key)
            result.messages.append(InboxMessage(message_id, account_id, received_at, body))
    result.messages.sort(key=lambda message: (message.received_at, message.message_id))
    return result
    # <<< TASK 17


def to_message_text(message: InboxMessage) -> str:
    """The text the triage step expects: an 'Account:' line when there's an account, then the body."""
    # >>> TASK 17
    return f"Account: {message.account_id}\n{message.body}" if message.account_id else message.body
    # <<< TASK 17

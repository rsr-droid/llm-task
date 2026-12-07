"""Task 17: loading the messy CSV export"""

from datetime import datetime

import pytest

from triage.config import DATA_DIR
from triage.ingest import load_inbox, normalise_account, normalise_header, parse_date, to_message_text


@pytest.mark.parametrize(
    "raw, expected",
    [(" Message ID ", "message_id"), ("Received At", "received_at"), ("BODY", "body"), ("account", "account")],
)
def test_normalise_header(raw, expected):
    assert normalise_header(raw) == expected


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("ACC-1001", "ACC-1001"),
        ("acc-1002", "ACC-1002"),
        ("ACC 1003", "ACC-1003"),
        ("1004", "ACC-1004"),
        (" acc1005 ", "ACC-1005"),
        ("ACC-99", None),
        ("", None),
        ("ACC-10011", None),
    ],
)
def test_normalise_account(raw, expected):
    assert normalise_account(raw) == expected


def test_parse_date_formats():
    assert parse_date("2026-12-01 09:15") == datetime(2026, 12, 1, 9, 15)
    assert parse_date("01/12/2026 10:02") == datetime(2026, 12, 1, 10, 2)
    assert parse_date("2 Dec 2026") == datetime(2026, 12, 2)
    assert parse_date("2026/12/02 12:00") is None


def test_load_inbox_keeps_clean_rows_in_time_order():
    result = load_inbox(DATA_DIR / "inbox.csv")
    assert [m.message_id for m in result.messages] == ["in-001", "in-002", "in-003", "in-006", "in-008", "in-009"]
    by_id = {m.message_id: m for m in result.messages}
    assert by_id["in-002"].body == "My card is frozen. How do I unfreeze it?"
    assert by_id["in-003"].body == "Where is my replacement card?\nI reported the old one lost last week."
    assert [by_id[i].account_id for i in ("in-003", "in-006", "in-008", "in-009")] == [
        "ACC-1004",
        "ACC-1003",
        None,
        None,
    ]


def test_load_inbox_rejects_bad_rows_with_reasons():
    result = load_inbox(DATA_DIR / "inbox.csv")
    assert [(r.row_number, r.message_id, r.reason) for r in result.rejected] == [
        (4, "in-004", "empty_body"),
        (5, "in-005", "bad_date"),
        (6, "in-002", "bad_row"),
        (8, "in-007", "duplicate_content"),
        (10, "", "missing_id"),
        (12, "in-001", "duplicate_id"),
    ]


def test_missing_column_raises(tmp_path):
    path = tmp_path / "bad.csv"
    path.write_text("Message ID,Account,Body\nx,ACC-1001,hi\n")
    with pytest.raises(ValueError, match="Missing column: received_at"):
        load_inbox(path)


def test_to_message_text():
    result = load_inbox(DATA_DIR / "inbox.csv")
    by_id = {m.message_id: m for m in result.messages}
    assert to_message_text(by_id["in-001"]).startswith("Account: ACC-1001\nI don't recognise")
    assert to_message_text(by_id["in-008"]) == "What time does the Leeds branch open on Saturday?"

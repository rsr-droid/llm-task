"""Task 16: SQL reports"""

import pytest

from triage.models import TriageResult
from triage.reports import category_counts, escalation_rate, escalations_by_plan, load_accounts, review_queue
from triage.repository import TriageRepository


def _r(message_id, category=None, urgency=None, account_id=None, escalate=False, status="triaged"):
    return TriageResult(
        message_id=message_id,
        status=status,
        category=category,
        urgency=urgency,
        account_id=account_id,
        needs_escalation=escalate,
        review_reason="invalid_output" if status == "needs_review" else None,
    )


@pytest.fixture
def conn(bank):
    repo = TriageRepository()
    for result in [
        _r("m1", "fraud", "high", "ACC-1001", escalate=True),
        _r("m2", "card_issue", "medium", "ACC-1002"),
        _r("m3", "fraud", "high", "ACC-1003", escalate=True),
        _r("m4", "payments", "low", "ACC-1001"),
        _r("m5", "card_issue", "medium", "ACC-1004"),
        _r("m6", status="needs_review"),
        _r("m7", "complaint", "medium", "ACC-1005", escalate=True),
    ]:
        repo.save(result)
    load_accounts(repo.connection, bank)
    return repo.connection


def test_category_counts(conn):
    assert category_counts(conn) == [("card_issue", 2), ("fraud", 2), ("complaint", 1), ("payments", 1)]


def test_escalation_rate_counts_triaged_only(conn):
    assert escalation_rate(conn) == pytest.approx(3 / 6)


def test_escalation_rate_when_empty():
    assert escalation_rate(TriageRepository().connection) == 0.0


def test_escalations_by_plan_includes_every_plan(conn):
    assert escalations_by_plan(conn) == [
        ("Basic Account", 1, 1),
        ("Everyday Current", 3, 1),
        ("Premier Current", 1, 0),
        ("Student Account", 1, 1),
    ]


def test_plan_with_no_messages_shows_zero(bank):
    repo = TriageRepository()
    load_accounts(repo.connection, bank)
    assert ("Premier Current", 0, 0) in escalations_by_plan(repo.connection)


def test_review_queue_order_and_limit(conn):
    assert review_queue(conn) == ["m1", "m3", "m7", "m6"]
    assert review_queue(conn, limit=2) == ["m1", "m3"]

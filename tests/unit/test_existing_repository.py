from triage.models import TriageResult
from triage.repository import TriageRepository


def test_save_and_get_round_trip():
    repo = TriageRepository()
    result = TriageResult(message_id="m1", status="triaged", category="fraud", urgency="high", account_id="ACC-1001")
    repo.save(result)
    assert repo.get("m1") == result


def test_save_twice_updates_the_row():
    repo = TriageRepository()
    repo.save(TriageResult(message_id="m1", status="needs_review", review_reason="invalid_output"))
    repo.save(TriageResult(message_id="m1", status="triaged", category="payments", urgency="low"))
    assert [r.status for r in repo.all()] == ["triaged"]


def test_get_missing_returns_none():
    assert TriageRepository().get("nope") is None

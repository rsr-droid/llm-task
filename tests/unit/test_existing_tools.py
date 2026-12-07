import pytest

from triage.tools import ToolError


def test_lookup_account_returns_public_fields(registry):
    result = registry.get("lookup_account").func(account_id="ACC-1003")
    assert result == {
        "account_id": "ACC-1003",
        "name": "Margaret Hill",
        "plan": "Basic Account",
        "balance_gbp": 312.00,
        "vulnerable": True,
    }


def test_lookup_unknown_account_raises_tool_error(registry):
    with pytest.raises(ToolError, match="No account with ID ACC-9999"):
        registry.get("lookup_account").func(account_id="ACC-9999")


def test_recent_transactions_are_limited(registry):
    result = registry.get("get_recent_transactions").func(account_id="ACC-1001", limit=2)
    assert len(result["transactions"]) == 2


def test_escalate_records_the_escalation(registry, escalations):
    registry.get("escalate_to_human").func(account_id="ACC-1001", reason="Disputed payments", priority="high")
    assert escalations.for_account("ACC-1001")[0].priority == "high"


def test_unknown_tool_raises_tool_error(registry):
    with pytest.raises(ToolError, match="Unknown tool: delete_account"):
        registry.get("delete_account")

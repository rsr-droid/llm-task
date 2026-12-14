"""Task 7: approve, deny or change tool calls"""

from claude_agent_sdk import PermissionResultAllow, PermissionResultDeny

from tests.conftest import TEST_SETTINGS
from triage.options import build_options
from triage.permissions import build_guarded_options, make_permission_check


async def test_calls_on_the_customers_account_are_allowed_unchanged():
    log = []
    check = make_permission_check("ACC-1001", log)
    args = {"account_id": "ACC-1001"}
    result = await check("mcp__bank__lookup_account", args, None)
    assert isinstance(result, PermissionResultAllow)
    assert result.updated_input == args
    assert log == [{"tool": "mcp__bank__lookup_account", "decision": "allow"}]


async def test_another_customers_account_is_denied_with_a_reason():
    log = []
    check = make_permission_check("ACC-1001", log)
    result = await check("mcp__bank__get_recent_transactions", {"account_id": "ACC-1003"}, None)
    assert isinstance(result, PermissionResultDeny)
    assert result.message == "You can only use tools on the customer's own account, ACC-1001."
    assert log == [{"tool": "mcp__bank__get_recent_transactions", "decision": "deny"}]


async def test_escalating_another_account_is_denied_too():
    check = make_permission_check("ACC-1001")
    args = {"account_id": "ACC-1002", "reason": "Suspected fraud on a different account", "priority": "high"}
    assert isinstance(await check("mcp__bank__escalate_to_human", args, None), PermissionResultDeny)


async def test_too_many_transactions_are_capped_not_denied():
    log = []
    check = make_permission_check("ACC-1001", log)
    result = await check("mcp__bank__get_recent_transactions", {"account_id": "ACC-1001", "limit": 500}, None)
    assert isinstance(result, PermissionResultAllow)
    assert result.updated_input == {"account_id": "ACC-1001", "limit": 20}
    assert log[-1]["decision"] == "allow_changed"


async def test_calls_without_an_account_are_allowed():
    result = await make_permission_check("ACC-1001")("Agent", {"subagent_type": "fraud-investigator"}, None)
    assert isinstance(result, PermissionResultAllow)


def test_guarded_tools_are_not_auto_approved(registry):
    base = build_options(registry, TEST_SETTINGS)
    options = build_guarded_options(registry, TEST_SETTINGS, "ACC-1001")
    gated = {
        "mcp__bank__lookup_account",
        "mcp__bank__get_recent_transactions",
        "mcp__bank__get_card_status",
        "mcp__bank__escalate_to_human",
    }
    assert not gated & set(options.allowed_tools)
    assert options.allowed_tools == [name for name in base.allowed_tools if name not in gated]
    assert options.permission_mode == "default"
    assert callable(options.can_use_tool)
    assert options.mcp_servers.keys() == base.mcp_servers.keys()

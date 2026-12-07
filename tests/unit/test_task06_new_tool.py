"""Task 6: the get_card_status tool"""

import json

import pytest

from tests.fake_anthropic import text_response, tool_use_response
from triage.agent import run_agent
from triage.tools import ToolError


def test_tool_is_registered_with_a_schema(registry):
    definition = next(d for d in registry.definitions() if d["name"] == "get_card_status")
    assert definition["input_schema"]["required"] == ["account_id"]
    assert definition["input_schema"]["properties"]["account_id"]["type"] == "string"
    assert len(definition["description"]) > 40


def test_returns_status_and_last_four_digits(registry):
    assert registry.get("get_card_status").func(account_id="ACC-1002") == {
        "account_id": "ACC-1002",
        "card_last4": "1177",
        "card_status": "frozen",
    }


def test_unknown_account_raises_tool_error(registry):
    with pytest.raises(ToolError, match="No account with ID ACC-0000"):
        registry.get("get_card_status").func(account_id="ACC-0000")


def test_agent_can_call_it(fake, llm, registry):
    fake.queue(tool_use_response(("get_card_status", {"account_id": "ACC-1004"})), text_response("It's on its way."))
    run_agent(llm, registry, "Account: ACC-1004\nWhere's my new card?")
    tool_result = fake.requests[1]["messages"][2]["content"][0]
    assert json.loads(tool_result["content"])["card_status"] == "lost_reported"

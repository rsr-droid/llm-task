"""Task 2: serve the bank's tools to the agent"""

import json

from triage.sdk_tools import build_sdk_tools, sdk_tool_name


def test_tool_names_use_the_mcp_prefix():
    assert sdk_tool_name("lookup_account") == "mcp__bank__lookup_account"


def test_every_registry_tool_is_wrapped_in_order(registry):
    tools = build_sdk_tools(registry)
    assert [t.name for t in tools] == registry.names()
    lookup = next(t for t in tools if t.name == "lookup_account")
    assert lookup.description == registry.get("lookup_account").description
    assert lookup.input_schema == registry.get("lookup_account").input_schema


async def test_a_wrapped_tool_returns_json_text(registry):
    lookup = next(t for t in build_sdk_tools(registry) if t.name == "lookup_account")
    result = await lookup.handler({"account_id": "ACC-1004"})
    assert json.loads(result["content"][0]["text"])["name"] == "Lena Novak"
    assert not result.get("is_error")


async def test_a_failing_tool_returns_its_error(registry):
    lookup = next(t for t in build_sdk_tools(registry) if t.name == "lookup_account")
    result = await lookup.handler({"account_id": "ACC-0000"})
    assert result == {"content": [{"type": "text", "text": "No account with ID ACC-0000"}], "is_error": True}


async def test_wrong_arguments_are_an_error_not_a_crash(registry):
    lookup = next(t for t in build_sdk_tools(registry) if t.name == "lookup_account")
    result = await lookup.handler({"acount": "ACC-1001"})
    assert result["is_error"] is True

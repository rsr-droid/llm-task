"""Task 5: run_agent and execute_tool"""

import json

from tests.fake_anthropic import text_response, tool_use_response
from triage.agent import execute_tool, run_agent
from triage.prompts import render_prompt


def test_answer_without_tools(fake, llm, registry):
    fake.queue(text_response("Branches open at 9am."))
    result = run_agent(llm, registry, "When do branches open?")
    assert (result.text, result.stop_reason, result.turns) == ("Branches open at 9am.", "end_turn", 1)
    request = fake.requests[0]
    assert request["tools"] == registry.definitions()
    assert request["system"] == render_prompt("agent_system")


def test_runs_a_tool_and_sends_the_result_back(fake, llm, registry):
    fake.queue(tool_use_response(("lookup_account", {"account_id": "ACC-1003"})), text_response("Hi Margaret."))
    result = run_agent(llm, registry, "Account: ACC-1003\nWas that call genuine?")
    tool_use_id = fake.requests[1]["messages"][1]["content"][0]["id"]
    tool_result = fake.requests[1]["messages"][2]["content"][0]
    assert tool_result["type"] == "tool_result"
    assert tool_result["tool_use_id"] == tool_use_id
    assert json.loads(tool_result["content"])["name"] == "Margaret Hill"
    assert result.text == "Hi Margaret."
    assert [call.name for call in result.tool_calls] == ["lookup_account"]


def test_handles_several_tool_calls_in_one_turn(fake, llm, registry):
    fake.queue(
        tool_use_response(
            ("lookup_account", {"account_id": "ACC-1001"}),
            ("get_recent_transactions", {"account_id": "ACC-1001", "limit": 3}),
        ),
        text_response("Done."),
    )
    result = run_agent(llm, registry, "Account: ACC-1001\nTwo payments I didn't make")
    results = fake.requests[1]["messages"][2]["content"]
    assert [block["type"] for block in results] == ["tool_result", "tool_result"]
    assert len(result.tool_calls) == 2


def test_tool_errors_go_back_to_the_model(fake, llm, registry):
    fake.queue(tool_use_response(("lookup_account", {"account_id": "ACC-9999"})), text_response("I can't find it."))
    result = run_agent(llm, registry, "Account: ACC-9999\nHelp")
    tool_result = fake.requests[1]["messages"][2]["content"][0]
    assert tool_result["is_error"] is True
    assert "No account with ID ACC-9999" in tool_result["content"]
    assert result.tool_calls[0].is_error


def test_unknown_tool_is_an_error_result_not_a_crash(fake, llm, registry):
    fake.queue(tool_use_response(("delete_account", {"account_id": "ACC-1001"})), text_response("Sorry."))
    run_agent(llm, registry, "Close my account")
    assert fake.requests[1]["messages"][2]["content"][0]["is_error"] is True


def test_stops_at_max_turns(fake, llm, registry):
    fake.queue(*[tool_use_response(("lookup_account", {"account_id": "ACC-1001"})) for _ in range(3)])
    result = run_agent(llm, registry, "Loop forever", max_turns=3)
    assert result.stop_reason == "max_turns"
    assert len(fake.requests) == 3


def test_other_stop_reasons_end_the_loop(fake, llm, registry):
    fake.queue(text_response("Partial", stop_reason="max_tokens"))
    result = run_agent(llm, registry, "Hi")
    assert (result.stop_reason, len(fake.requests)) == ("max_tokens", 1)


def test_messages_hold_the_whole_conversation(fake, llm, registry):
    fake.queue(tool_use_response(("lookup_account", {"account_id": "ACC-1002"})), text_response("Hi Tom."))
    result = run_agent(llm, registry, "Account: ACC-1002\nHi")
    roles = [message["role"] for message in result.messages]
    assert roles == ["user", "assistant", "user", "assistant"]


def test_continues_from_earlier_messages(fake, llm, registry):
    history = [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello, how can I help?"}]
    fake.queue(text_response("Sure."))
    run_agent(llm, registry, "What's my balance?", messages=history)
    assert fake.requests[0]["messages"][:2] == history
    assert history == [{"role": "user", "content": "Hi"}, {"role": "assistant", "content": "Hello, how can I help?"}]


def test_usage_is_recorded_every_turn(fake, llm, registry):
    fake.queue(tool_use_response(("lookup_account", {"account_id": "ACC-1002"})), text_response("Hi Tom."))
    run_agent(llm, registry, "Hi")
    assert llm.usage.calls == 2


def test_execute_tool_returns_json_or_error(registry):
    content, is_error = execute_tool(registry, "lookup_account", {"account_id": "ACC-1002"})
    assert (json.loads(content)["name"], is_error) == ("Tom Okafor", False)
    content, is_error = execute_tool(registry, "lookup_account", {"wrong_arg": "x"})
    assert is_error is True

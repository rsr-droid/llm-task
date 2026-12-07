"""Task 8: fix the bugs in summary_agent.py"""

from tests.fake_anthropic import text_response, tool_use_response
from triage.summary_agent import summarise_account


def test_simple_summary(fake, llm, registry):
    fake.queue(tool_use_response(("lookup_account", {"account_id": "ACC-1002"})), text_response("- Tom Okafor"))
    assert summarise_account(llm, registry, "ACC-1002") == "- Tom Okafor"


def test_two_tool_calls_in_one_turn(fake, llm, registry):
    fake.queue(
        tool_use_response(
            ("lookup_account", {"account_id": "ACC-1001"}),
            ("get_recent_transactions", {"account_id": "ACC-1001"}),
        ),
        text_response("- Two LUXEWATCH payments"),
    )
    assert summarise_account(llm, registry, "ACC-1001") == "- Two LUXEWATCH payments"


def test_tool_failure_does_not_crash(fake, llm, registry):
    fake.queue(tool_use_response(("lookup_account", {"account_id": "ACC-0000"})), text_response("No such account."))
    assert summarise_account(llm, registry, "ACC-0000") == "No such account."
    assert fake.requests[1]["messages"][2]["content"][0]["is_error"] is True


def test_stops_when_the_model_keeps_calling_tools(fake, llm, registry):
    fake.queue(*[tool_use_response(("lookup_account", {"account_id": "ACC-1001"})) for _ in range(5)])
    assert summarise_account(llm, registry, "ACC-1001") == "Summary unavailable: the agent did not finish."
    assert fake.remaining == 0


def test_truncated_response_returns_its_text(fake, llm, registry):
    fake.queue(text_response("- Priya Shah, Everyday Cur", stop_reason="max_tokens"))
    assert summarise_account(llm, registry, "ACC-1001") == "- Priya Shah, Everyday Cur"


def test_reply_with_text_after_a_non_text_block(fake, llm, registry):
    response = text_response("- Daniel Reyes")
    response["content"].insert(0, {"type": "thinking", "thinking": "Let me write it.", "signature": "sig"})
    fake.queue(response)
    assert summarise_account(llm, registry, "ACC-1005") == "- Daniel Reyes"


def test_usage_is_recorded(fake, llm, registry):
    fake.queue(text_response("- Summary"))
    summarise_account(llm, registry, "ACC-1005")
    assert llm.usage.calls == 1

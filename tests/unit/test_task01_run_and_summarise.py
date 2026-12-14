"""Task 1: run a query and summarise what happened"""

from claude_agent_sdk import ClaudeAgentOptions

from tests.fake_sdk import result, text, tool_call
from triage.agent import RunSummary, run_agent, summarise_run


def test_summary_of_a_normal_run():
    messages = [
        tool_call("mcp__bank__get_card_status", account_id="ACC-1002"),
        text("Your card is frozen."),
        result("Your card is frozen.", num_turns=3, cost=0.0042),
    ]
    assert summarise_run(messages) == RunSummary(
        "Your card is frozen.", 3, 0.0042, False, ["mcp__bank__get_card_status"]
    )


def test_text_falls_back_to_the_main_agents_last_message():
    messages = [text("Checking."), text("Inside a subagent.", parent="p1"), text("Done here."), result(None)]
    assert summarise_run(messages).text == "Done here."


def test_no_result_message_is_an_error():
    run = summarise_run([text("Partial")])
    assert (run.is_error, run.text, run.num_turns, run.total_cost_usd) == (True, "Partial", 0, None)


def test_error_results_are_errors():
    run = summarise_run([result(None, subtype="error_max_turns", is_error=True)])
    assert run.is_error is True


def test_tool_calls_include_subagents_in_order():
    messages = [tool_call("Agent"), tool_call("mcp__bank__lookup_account", parent="id-Agent"), result("ok")]
    assert summarise_run(messages).tool_calls == ["Agent", "mcp__bank__lookup_account"]


async def test_run_agent_uses_the_runner(fake_run):
    fake_run.add([text("Hello."), result("Hello.")])
    options = ClaudeAgentOptions(model="claude-fake")
    summary = await run_agent("Hi", options)
    assert summary.text == "Hello."
    assert fake_run.calls == [("Hi", options)]

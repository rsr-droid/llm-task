"""Task 9c: a conversation in which any turn can hand work to a subagent"""

import asyncio

from tests.conftest import TEST_SETTINGS
from tests.fake_sdk import result, text, tool_call
from triage.agent import RunSummary
from triage.chat import SdkChat, orchestrator_chat
from triage.subagents import OrchestratorSummary


class FakeClient:
    """Stands in for ClaudeSDKClient: records queries and plays back one queued reply per query."""

    def __init__(self, *replies):
        self.replies = list(replies)
        self.queries = []

    async def connect(self, prompt=None):
        pass

    async def disconnect(self):
        pass

    async def interrupt(self):
        pass

    async def query(self, prompt, session_id="default"):
        self.queries.append(prompt)

    async def receive_response(self):
        await asyncio.sleep(0)
        for message in self.replies.pop(0):
            yield message


def test_chat_uses_options_it_is_given(registry):
    options = object()
    chat = SdkChat(registry, TEST_SETTINGS, client=FakeClient(), options=options)
    assert chat.options is options


def test_orchestrator_chat_has_the_agent_tool_and_subagents(registry):
    subagent_log = []
    chat = orchestrator_chat(registry, TEST_SETTINGS, subagent_log=subagent_log, client=FakeClient())
    assert chat.options.tools == ["Agent"]
    assert "Agent" in chat.options.allowed_tools
    assert "fraud-investigator" in chat.options.agents
    assert len(chat.options.hooks["SubagentStop"]) == 1


async def test_each_turn_reports_its_delegations(registry):
    first = [text("Your card is active."), result("Your card is active.")]
    second = [
        tool_call("Agent", tool_id="t1", subagent_type="fraud-investigator", prompt="ACC-1001: check LUXEWATCH"),
        tool_call("mcp__bank__get_recent_transactions", parent="t1", account_id="ACC-1001"),
        text("Two LUXEWATCH payments look unauthorised.", parent="t1"),
        text("I've flagged both payments."),
        result("I've flagged both payments.", num_turns=3),
    ]
    client = FakeClient(first, second)
    async with orchestrator_chat(registry, TEST_SETTINGS, client=client) as chat:
        one = await chat.send("Account ACC-1001. Is my card working?")
        two = await chat.send("I also don't recognise two LUXEWATCH payments.")
    assert isinstance(one, OrchestratorSummary) and one.delegations == []
    assert two.delegations == ["fraud-investigator"]
    assert two.subagent_tool_calls == ["mcp__bank__get_recent_transactions"]
    assert two.text == "I've flagged both payments."
    assert chat.turns == [one, two]
    assert client.queries == ["Account ACC-1001. Is my card working?", "I also don't recognise two LUXEWATCH payments."]


async def test_a_plain_chat_still_returns_task_1_summaries(registry):
    client = FakeClient([text("Hello."), result("Hello.")])
    async with SdkChat(registry, TEST_SETTINGS, client=client) as chat:
        reply = await chat.send("Hi")
    assert isinstance(reply, RunSummary)

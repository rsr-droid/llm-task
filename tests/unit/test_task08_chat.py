"""Task 8: a multi-turn conversation with ClaudeSDKClient (unit tests use a fake client)"""

import asyncio

import pytest
from claude_agent_sdk import AssistantMessage, ResultMessage, TextBlock

from tests.conftest import TEST_SETTINGS
from triage.chat import SdkChat


def reply(text, turns=1):
    return [
        AssistantMessage(content=[TextBlock(text=text)], model="claude-fake"),
        ResultMessage(
            subtype="success",
            duration_ms=1,
            duration_api_ms=1,
            is_error=False,
            num_turns=turns,
            session_id="s1",
            total_cost_usd=0.001,
            result=text,
        ),
    ]


class FakeClient:
    """Stands in for ClaudeSDKClient: records queries and plays back one queued reply per query."""

    def __init__(self, *replies, delay=0.0):
        self.replies = list(replies)
        self.delay = delay
        self.queries = []
        self.calls = []

    async def connect(self, prompt=None):
        self.calls.append("connect")

    async def disconnect(self):
        self.calls.append("disconnect")

    async def interrupt(self):
        self.calls.append("interrupt")

    async def query(self, prompt, session_id="default"):
        self.queries.append(prompt)

    async def receive_response(self):
        await asyncio.sleep(self.delay)
        for message in self.replies.pop(0):
            yield message


async def test_two_messages_share_one_client(registry):
    client = FakeClient(reply("Your card is frozen."), reply("Open the app, then Card, then Unfreeze.", turns=2))
    async with SdkChat(registry, TEST_SETTINGS, client=client) as chat:
        first = await chat.send("Account: ACC-1002. Why is my card frozen?")
        second = await chat.send("How do I unfreeze it?")
    assert client.queries == ["Account: ACC-1002. Why is my card frozen?", "How do I unfreeze it?"]
    assert client.calls == ["connect", "disconnect"]
    assert (first.text, second.text, second.num_turns) == (
        "Your card is frozen.",
        "Open the app, then Card, then Unfreeze.",
        2,
    )
    assert [turn.text for turn in chat.turns] == [first.text, second.text]


async def test_blank_messages_are_rejected_without_a_query(registry):
    client = FakeClient()
    chat = SdkChat(registry, TEST_SETTINGS, client=client)
    with pytest.raises(ValueError, match="Message must not be empty"):
        await chat.send("   ")
    assert client.queries == [] and chat.turns == []


async def test_a_slow_reply_is_interrupted(registry):
    client = FakeClient(reply("too late"), delay=0.5)
    chat = SdkChat(registry, TEST_SETTINGS, client=client)
    with pytest.raises(TimeoutError, match="No reply within 0.05 seconds"):
        await chat.send("Hello", timeout=0.05)
    assert client.calls == ["interrupt"]
    assert chat.turns == []


def test_default_client_uses_task_10_options(registry, monkeypatch):
    created = []
    monkeypatch.setattr("triage.chat.ClaudeSDKClient", lambda options: created.append(options) or "client")
    chat = SdkChat(registry, TEST_SETTINGS)
    assert chat.client == "client"
    assert created == [chat.options]
    assert chat.options.permission_mode == "dontAsk"
    assert chat.options.allowed_tools == [f"mcp__bank__{name}" for name in registry.names()]

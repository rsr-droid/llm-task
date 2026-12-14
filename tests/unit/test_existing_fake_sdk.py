import pytest

from tests.fake_sdk import FakeRun, result, text, tool_call
from triage import runner


async def test_fake_run_plays_back_replies_and_records_calls(fake_run):
    fake_run.add([text("Hello."), result("Hello.")])
    messages = await runner.run("Hi", "options")
    assert [type(m).__name__ for m in messages] == ["AssistantMessage", "ResultMessage"]
    assert fake_run.calls == [("Hi", "options")]


async def test_a_reply_can_be_a_function():
    fake = FakeRun()
    fake.add(lambda prompt, options: [text(prompt.upper())])
    [message] = await fake("hi", None)
    assert message.content[0].text == "HI"


async def test_too_many_calls_is_a_clear_error():
    with pytest.raises(AssertionError, match="more times than replies"):
        await FakeRun()("Hi", None)


def test_message_helpers():
    call = tool_call("mcp__bank__lookup_account", parent="p1", account_id="ACC-1001")
    assert (call.content[0].name, call.content[0].input, call.parent_tool_use_id) == (
        "mcp__bank__lookup_account",
        {"account_id": "ACC-1001"},
        "p1",
    )
    assert result(structured_output={"a": 1}).structured_output == {"a": 1}

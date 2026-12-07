"""Task 9: ChatSession"""

from tests.fake_anthropic import text_response, tool_use_response
from triage.session import ChatSession


def test_second_turn_includes_the_first(fake, llm, registry):
    session = ChatSession(llm, registry)
    fake.queue(text_response("Hello Tom."), text_response("It was frozen after an unusual payment."))
    assert session.send("Hi, it's Tom") == "Hello Tom."
    session.send("Why is my card frozen?")
    sent = fake.requests[1]["messages"]
    assert [m["role"] for m in sent] == ["user", "assistant", "user"]
    assert sent[2]["content"] == "Why is my card frozen?"


def test_tool_calls_stay_in_history(fake, llm, registry):
    session = ChatSession(llm, registry)
    fake.queue(
        tool_use_response(("get_card_status", {"account_id": "ACC-1002"})),
        text_response("Your card is frozen."),
        text_response("You can unfreeze it in the app."),
    )
    session.send("Account: ACC-1002\nIs my card OK?")
    session.send("How do I fix it?")
    sent_types = [
        block["type"]
        for message in fake.requests[2]["messages"]
        if isinstance(message["content"], list)
        for block in message["content"]
    ]
    assert "tool_use" in sent_types and "tool_result" in sent_types


def test_trims_to_max_messages_without_splitting_tool_pairs(fake, llm, registry):
    session = ChatSession(llm, registry, max_messages=4)
    fake.queue(
        text_response("Hello."),
        tool_use_response(("lookup_account", {"account_id": "ACC-1001"})),
        text_response("Hi Priya."),
        text_response("Anything else?"),
    )
    session.send("Hi")
    session.send("Account: ACC-1001\nWho am I?")
    session.send("Thanks")
    assert len(session.messages) <= 4
    first = session.messages[0]
    assert first["role"] == "user" and isinstance(first["content"], str)


def test_reset_clears_history(fake, llm, registry):
    session = ChatSession(llm, registry)
    fake.queue(text_response("Hello."), text_response("Hello again."))
    session.send("Hi")
    session.reset()
    session.send("Hi")
    assert len(fake.requests[1]["messages"]) == 1

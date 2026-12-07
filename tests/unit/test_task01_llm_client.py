"""Task 1: LLMClient.complete"""

import logging

from tests.fake_anthropic import text_response, tool_use_response


def test_string_becomes_a_single_user_message(fake, llm):
    fake.queue(text_response("Hello"))
    llm.complete("Hi there")
    assert fake.requests[0]["messages"] == [{"role": "user", "content": "Hi there"}]


def test_sends_model_and_max_tokens_from_settings(fake, llm):
    fake.queue(text_response("Hello"))
    llm.complete("Hi")
    assert fake.requests[0]["model"] == "claude-fake"
    assert fake.requests[0]["max_tokens"] == 500


def test_max_tokens_argument_overrides_settings(fake, llm):
    fake.queue(text_response("Hello"))
    llm.complete("Hi", max_tokens=50)
    assert fake.requests[0]["max_tokens"] == 50


def test_system_prompt_is_sent_only_when_given(fake, llm):
    fake.queue(text_response("a"), text_response("b"))
    llm.complete("Hi", system="Be brief.")
    llm.complete("Hi")
    assert fake.requests[0]["system"] == "Be brief."
    assert "system" not in fake.requests[1]


def test_multi_turn_messages_are_sent_as_given(fake, llm):
    history = [
        {"role": "user", "content": "My card is frozen."},
        {"role": "assistant", "content": "I can help with that."},
        {"role": "user", "content": "Why was it frozen?"},
    ]
    fake.queue(text_response("Because..."))
    llm.complete(history)
    assert fake.requests[0]["messages"] == history


def test_returns_text_stop_reason_and_tokens(fake, llm):
    fake.queue(text_response("Hello", input_tokens=12, output_tokens=3))
    completion = llm.complete("Hi")
    assert (completion.text, completion.stop_reason) == ("Hello", "end_turn")
    assert (completion.input_tokens, completion.output_tokens) == (12, 3)


def test_joins_text_blocks_and_ignores_other_blocks(fake, llm):
    response = tool_use_response(("lookup_account", {"account_id": "ACC-1001"}), text="Let me check. ")
    response["content"].append({"type": "text", "text": "One moment."})
    fake.queue(response)
    assert llm.complete("Hi").text == "Let me check. One moment."


def test_usage_totals_accumulate(fake, llm):
    fake.queue(
        text_response("a", input_tokens=10, output_tokens=2), text_response("b", input_tokens=5, output_tokens=1)
    )
    llm.complete("one")
    llm.complete("two")
    assert (llm.usage.calls, llm.usage.input_tokens, llm.usage.output_tokens) == (2, 15, 3)


def test_warns_when_truncated(fake, llm, caplog):
    fake.queue(text_response("Partial answ", stop_reason="max_tokens"))
    with caplog.at_level(logging.WARNING):
        completion = llm.complete("Write a long essay")
    assert completion.stop_reason == "max_tokens"
    assert "Response truncated at max_tokens" in caplog.messages

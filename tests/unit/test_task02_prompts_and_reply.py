"""Task 2: render_prompt and draft_reply"""

import pytest

from tests.fake_anthropic import text_response
from triage.prompts import PromptError, render_prompt
from triage.reply import draft_reply


def test_render_fills_variables():
    text = render_prompt("reply_user", customer_name="Priya", category="fraud", message="Help")
    assert "Customer name: Priya" in text
    assert "Category: fraud" in text
    assert text.endswith("Write the reply.")


def test_render_without_variables():
    assert render_prompt("reply_system").startswith("You write replies")


def test_missing_variable_raises_clear_error():
    with pytest.raises(PromptError, match="Missing variable 'message' for prompt 'reply_user'"):
        render_prompt("reply_user", customer_name="Priya", category="fraud")


def test_unknown_prompt_raises_clear_error():
    with pytest.raises(PromptError, match="Unknown prompt 'nope'"):
        render_prompt("nope")


def test_draft_reply_uses_both_templates(fake, llm):
    fake.queue(text_response("  Hi Priya, we're on it.  "))
    reply = draft_reply(llm, "Two payments I didn't make", customer_name="Priya", category="fraud")
    request = fake.requests[0]
    assert reply == "Hi Priya, we're on it."
    assert request["system"] == render_prompt("reply_system")
    assert request["messages"][0]["content"] == render_prompt(
        "reply_user", customer_name="Priya", category="fraud", message="Two payments I didn't make"
    )

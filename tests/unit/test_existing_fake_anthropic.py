"""Checks that the fake API server behaves like the real one. These pass before you start."""

import anthropic
import pytest

from tests.fake_anthropic import error_response, protocol_problem, text_response


def test_fake_returns_queued_message(fake):
    fake.queue(text_response("hello"))
    response = fake.client().messages.create(model="m", max_tokens=10, messages=[{"role": "user", "content": "hi"}])
    assert response.content[0].text == "hello"
    assert fake.requests[0]["messages"] == [{"role": "user", "content": "hi"}]


def test_fake_raises_real_sdk_errors(fake):
    fake.queue(error_response(429, "rate_limit_error"))
    with pytest.raises(anthropic.RateLimitError):
        fake.client().messages.create(model="m", max_tokens=10, messages=[{"role": "user", "content": "hi"}])


def test_unexpected_extra_call_is_a_clear_error(fake):
    with pytest.raises(anthropic.BadRequestError, match=r"\[fake server\] Unexpected API call #1"):
        fake.client().messages.create(model="m", max_tokens=10, messages=[{"role": "user", "content": "hi"}])


def test_protocol_rejects_missing_tool_result():
    body = {
        "model": "m",
        "max_tokens": 10,
        "messages": [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "x", "input": {}}]},
            {"role": "user", "content": "next"},
        ],
    }
    assert "without `tool_result`" in protocol_problem(body)


def test_protocol_rejects_text_before_tool_result():
    body = {
        "model": "m",
        "max_tokens": 10,
        "messages": [
            {"role": "user", "content": "hi"},
            {"role": "assistant", "content": [{"type": "tool_use", "id": "t1", "name": "x", "input": {}}]},
            {
                "role": "user",
                "content": [{"type": "text", "text": "here"}, {"type": "tool_result", "tool_use_id": "t1"}],
            },
        ],
    }
    assert "must come first" in protocol_problem(body)

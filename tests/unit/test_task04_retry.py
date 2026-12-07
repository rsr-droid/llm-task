"""Task 4: call_with_retry, and LLMClient.complete using it"""

import logging

import anthropic
import pytest

from tests.fake_anthropic import error_response, text_response
from triage.retry import call_with_retry


def no_jitter():
    return 0.0


def test_retries_rate_limit_then_succeeds(fake):
    client = fake.client()
    fake.queue(error_response(429, "rate_limit_error"), text_response("ok"))
    delays = []
    response = call_with_retry(
        lambda: client.messages.create(model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}]),
        sleep=delays.append,
        rng=no_jitter,
    )
    assert response.content[0].text == "ok"
    assert delays == [1.0]


def test_backoff_doubles_and_is_capped(fake):
    client = fake.client()
    fake.queue(*[error_response(529, "overloaded_error")] * 3, text_response("ok"))
    delays = []
    call_with_retry(
        lambda: client.messages.create(model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}]),
        max_attempts=4,
        base_delay=2.0,
        max_delay=5.0,
        sleep=delays.append,
        rng=no_jitter,
    )
    assert delays == [2.0, 4.0, 5.0]


def test_jitter_adds_up_to_ten_percent(fake):
    client = fake.client()
    fake.queue(error_response(500, "api_error"), text_response("ok"))
    delays = []
    call_with_retry(
        lambda: client.messages.create(model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}]),
        sleep=delays.append,
        rng=lambda: 1.0,
    )
    assert delays == [pytest.approx(1.1)]


def test_retry_after_header_wins(fake):
    client = fake.client()
    fake.queue(error_response(429, "rate_limit_error", headers={"retry-after": "7"}), text_response("ok"))
    delays = []
    call_with_retry(
        lambda: client.messages.create(model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}]),
        sleep=delays.append,
        rng=no_jitter,
    )
    assert delays == [7.0]


def test_gives_up_after_max_attempts(fake):
    client = fake.client()
    fake.queue(*[error_response(429, "rate_limit_error")] * 3)
    delays = []
    with pytest.raises(anthropic.RateLimitError):
        call_with_retry(
            lambda: client.messages.create(model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}]),
            max_attempts=3,
            sleep=delays.append,
            rng=no_jitter,
        )
    assert len(delays) == 2


def test_does_not_retry_bad_requests(fake):
    client = fake.client()
    fake.queue(error_response(400, "invalid_request_error"))
    delays = []
    with pytest.raises(anthropic.BadRequestError):
        call_with_retry(
            lambda: client.messages.create(model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}]),
            sleep=delays.append,
        )
    assert delays == []


def test_logs_each_retry(fake, caplog):
    client = fake.client()
    fake.queue(error_response(529, "overloaded_error"), text_response("ok"))
    with caplog.at_level(logging.WARNING):
        call_with_retry(
            lambda: client.messages.create(model="m", max_tokens=5, messages=[{"role": "user", "content": "x"}]),
            sleep=lambda _: None,
            rng=no_jitter,
        )
    assert "Retrying after OverloadedError (attempt 1 of 4)" in caplog.messages


def test_complete_retries(fake, llm, monkeypatch):
    monkeypatch.setattr("time.sleep", lambda _: None)
    fake.queue(error_response(429, "rate_limit_error"), text_response("Recovered"))
    assert llm.complete("Hi").text == "Recovered"

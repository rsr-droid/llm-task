"""Task 23: removing personal details"""

import logging

import pytest

from tests.fake_anthropic import json_response, text_response
from triage.pipeline import handle_message
from triage.privacy import redact


@pytest.mark.parametrize(
    "text, expected, counts",
    [
        ("Card 4111 1111 1111 1111 was used", "Card [CARD] was used", {"CARD": 1}),
        ("card 4111-1111-1111-1111", "card [CARD]", {"CARD": 1}),
        ("Email me at priya.shah+bank@example.co.uk", "Email me at [EMAIL]", {"EMAIL": 1}),
        ("Call 07700 900 123 or +44 7700 900123", "Call [PHONE] or [PHONE]", {"PHONE": 2}),
        (
            "Sort code 20-45-67, account 12345678",
            "Sort code [SORT_CODE], account [ACCOUNT_NUMBER]",
            {"SORT_CODE": 1, "ACCOUNT_NUMBER": 1},
        ),
        ("Account: ACC-1001 on 2026-12-01, £899.00", "Account: ACC-1001 on 2026-12-01, £899.00", {}),
    ],
)
def test_redact(text, expected, counts):
    result = redact(text)
    assert (result.text, result.counts) == (expected, counts)
    assert result.total == sum(counts.values())


def test_handle_message_sends_only_redacted_text(fake, llm, registry, escalations, caplog):
    triage_output = {
        "category": "fraud",
        "urgency": "high",
        "account_id": "ACC-1001",
        "summary": "s",
        "needs_escalation": True,
    }
    fake.queue(json_response(triage_output), text_response("We're on it."))
    message = "Account: ACC-1001\nMy card 4111 1111 1111 1111 was used. Email priya@example.com"
    with caplog.at_level(logging.INFO):
        handle_message(llm, registry, escalations, "m1", message)
    for request in fake.requests:
        sent = request["messages"][0]["content"]
        assert "4111" not in sent and "priya@example.com" not in sent
        assert "[CARD]" in sent and "ACC-1001" in sent
    assert "Redacted 2 items from m1" in caplog.messages

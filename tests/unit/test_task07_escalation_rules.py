"""Task 7: handle_message and the escalation rules"""

import logging

from tests.fake_anthropic import json_response, text_response, tool_use_response
from triage.pipeline import handle_message

FRAUD = {
    "category": "fraud",
    "urgency": "high",
    "account_id": "ACC-1001",
    "summary": "Unrecognised payments.",
    "needs_escalation": True,
}
ENQUIRY = {
    "category": "general_enquiry",
    "urgency": "low",
    "account_id": "ACC-1002",
    "summary": "Asks about limits.",
    "needs_escalation": False,
}


def test_fraud_is_escalated_even_if_the_agent_does_not(fake, llm, registry, escalations, caplog):
    fake.queue(json_response(FRAUD), text_response("Please don't worry."))
    with caplog.at_level(logging.INFO):
        result = handle_message(llm, registry, escalations, "m1", "Account: ACC-1001\nPayments I didn't make")
    [escalation] = escalations.for_account("ACC-1001")
    assert (escalation.reason, escalation.priority) == ("Automatic: suspected fraud", "high")
    assert result.auto_escalated is True
    assert "Auto-escalated ACC-1001: Automatic: suspected fraud" in caplog.messages


def test_no_double_escalation_when_the_agent_already_escalated(fake, llm, registry, escalations):
    fake.queue(
        json_response(FRAUD),
        tool_use_response(
            ("escalate_to_human", {"account_id": "ACC-1001", "reason": "Disputed card payments", "priority": "high"})
        ),
        text_response("I've passed this to our fraud team."),
    )
    result = handle_message(llm, registry, escalations, "m1", "Account: ACC-1001\nPayments I didn't make")
    assert len(escalations.for_account("ACC-1001")) == 1
    assert result.auto_escalated is False


def test_triage_flag_escalates_with_triage_urgency(fake, llm, registry, escalations):
    vulnerable = {**ENQUIRY, "account_id": "ACC-1003", "urgency": "medium", "needs_escalation": True}
    fake.queue(json_response(vulnerable), text_response("Here's the answer."))
    handle_message(llm, registry, escalations, "m2", "Account: ACC-1003\nQuestion")
    [escalation] = escalations.for_account("ACC-1003")
    assert (escalation.reason, escalation.priority) == ("Automatic: flagged for escalation by triage", "medium")


def test_normal_message_is_not_escalated(fake, llm, registry, escalations):
    fake.queue(json_response(ENQUIRY), text_response("The limit is in the app."))
    result = handle_message(llm, registry, escalations, "m3", "Account: ACC-1002\nWhat's my limit?")
    assert escalations.items == []
    assert result.agent.text == "The limit is in the app."


def test_agent_sees_the_triage(fake, llm, registry, escalations):
    fake.queue(json_response(ENQUIRY), text_response("Answer."))
    handle_message(llm, registry, escalations, "m3", "Account: ACC-1002\nWhat's my limit?")
    sent = fake.requests[1]["messages"][0]["content"]
    assert sent == "Account: ACC-1002\nWhat's my limit?\n\nTriage: category=general_enquiry, urgency=low"


def test_needs_review_skips_the_agent_and_escalates(fake, llm, registry, escalations):
    fake.queue(json_response("not json"))
    result = handle_message(llm, registry, escalations, "m4", "???")
    [escalation] = escalations.for_account("UNKNOWN")
    assert (escalation.reason, escalation.priority) == ("Needs human review: invalid_output", "medium")
    assert result.agent is None
    assert len(fake.requests) == 1

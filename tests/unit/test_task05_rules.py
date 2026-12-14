"""Task 5: escalation rules in code around the agent"""

import logging

from tests.fake_sdk import result, text
from triage.pipeline import handle_message

FRAUD = {
    "category": "fraud",
    "urgency": "high",
    "account_id": "ACC-1001",
    "summary": "Two payments the customer didn't make.",
    "needs_escalation": True,
}
CARD = {**FRAUD, "category": "card_issue", "urgency": "medium", "needs_escalation": False}


def agent_reply(text_reply="Please don't worry.", escalate_with=None):
    def reply(prompt, options):
        if escalate_with is not None:
            escalate_with.add("ACC-1001", "Agent escalated it", "high")
        return [text(text_reply), result(text_reply, num_turns=2)]

    return reply


async def test_fraud_is_escalated_when_the_agent_doesnt(fake_run, registry, escalations, settings, caplog):
    fake_run.add([result(structured_output=FRAUD)], agent_reply())
    with caplog.at_level(logging.INFO):
        handled = await handle_message("m1", "Account: ACC-1001\nTwo payments", registry, escalations, settings)
    assert handled.auto_escalated is True
    assert [(e.reason, e.priority) for e in escalations.for_account("ACC-1001")] == [
        ("Automatic: suspected fraud", "high")
    ]
    assert "Auto-escalated ACC-1001: Automatic: suspected fraud" in caplog.text
    assert fake_run.calls[1][0] == "Account: ACC-1001\nTwo payments\n\nTriage: category=fraud, urgency=high"


async def test_never_escalates_twice(fake_run, registry, escalations, settings):
    fake_run.add([result(structured_output=FRAUD)], agent_reply(escalate_with=escalations))
    handled = await handle_message("m1", "Account: ACC-1001\nTwo payments", registry, escalations, settings)
    assert handled.auto_escalated is False
    assert len(escalations.for_account("ACC-1001")) == 1


async def test_needs_escalation_uses_the_triage_urgency(fake_run, registry, escalations, settings):
    flagged = {**CARD, "needs_escalation": True}
    fake_run.add([result(structured_output=flagged)], agent_reply())
    await handle_message("m2", "Account: ACC-1001\nHelp", registry, escalations, settings)
    [entry] = escalations.for_account("ACC-1001")
    assert (entry.reason, entry.priority) == ("Automatic: flagged for escalation by triage", "medium")


async def test_ordinary_messages_are_not_escalated(fake_run, registry, escalations, settings):
    fake_run.add([result(structured_output=CARD)], agent_reply("Open the app to unfreeze it."))
    handled = await handle_message("m3", "Account: ACC-1001\nFrozen card", registry, escalations, settings)
    assert (handled.auto_escalated, handled.agent.text) == (False, "Open the app to unfreeze it.")
    assert escalations.for_account("ACC-1001") == []


async def test_needs_review_skips_the_agent(fake_run, registry, escalations, settings):
    fake_run.add([result(structured_output={"category": "mortgage"})])
    handled = await handle_message("m4", "???", registry, escalations, settings)
    assert (handled.agent, handled.auto_escalated, len(fake_run.calls)) == (None, False, 1)
    [entry] = escalations.for_account("UNKNOWN")
    assert (entry.reason, entry.priority) == ("Needs human review: invalid_output", "medium")

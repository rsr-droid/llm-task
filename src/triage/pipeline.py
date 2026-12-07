"""The end-to-end flow for one message: triage, agent, then the escalation rules (Task 7)."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from triage.agent import AgentResult, run_agent
from triage.bank import EscalationLog
from triage.classify import triage
from triage.llm import LLMClient
from triage.models import TriageResult
from triage.privacy import redact
from triage.tools import ToolRegistry

logger = logging.getLogger(__name__)


@dataclass
class HandleResult:
    triage: TriageResult
    agent: AgentResult | None
    auto_escalated: bool


def handle_message(
    llm: LLMClient, registry: ToolRegistry, escalations: EscalationLog, message_id: str, message: str
) -> HandleResult:
    """Triage the message, let the agent work on it, then apply the escalation rules in code."""
    # >>> TASK 7
    redaction = redact(message)
    if redaction.total:
        logger.info(f"Redacted {redaction.total} items from {message_id}")
    message = redaction.text
    result = triage(llm, message_id, message)
    account_id = result.account_id or "UNKNOWN"

    if result.status == "needs_review":
        reason = f"Needs human review: {result.review_reason}"
        escalations.add(account_id, reason, "medium")
        logger.info(f"Auto-escalated {account_id}: {reason}")
        return HandleResult(triage=result, agent=None, auto_escalated=True)

    prompt = f"{message}\n\nTriage: category={result.category}, urgency={result.urgency}"
    agent_result = run_agent(llm, registry, prompt)

    auto_escalated = False
    if (result.category == "fraud" or result.needs_escalation) and not escalations.for_account(account_id):
        if result.category == "fraud":
            reason, priority = "Automatic: suspected fraud", "high"
        else:
            reason, priority = "Automatic: flagged for escalation by triage", result.urgency or "medium"
        escalations.add(account_id, reason, priority)
        logger.info(f"Auto-escalated {account_id}: {reason}")
        auto_escalated = True
    return HandleResult(triage=result, agent=agent_result, auto_escalated=auto_escalated)
    # <<< TASK 7

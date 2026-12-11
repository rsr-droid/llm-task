"""The end-to-end flow for one message: triage, agent, then the escalation rules (Task 7)."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from triage.agent import AgentResult, run_agent
from triage.bank import EscalationLog
from triage.llm import LLMClient
from triage.models import TriageResult
from triage.tools import ToolRegistry

from triage.classify import triage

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
    # Req 1: triage first (Task 3). If the model couldn't find an account ID, use "UNKNOWN"
    # so escalations still have something to file against.
    result = triage(llm, message_id, message)
    account_id = result.account_id or 'UNKNOWN'

    # Req 2: triage output was bad (invalid JSON, truncated, refusal...). We can't trust the category,
    # so DON'T run the agent. Hand it straight to a person at medium priority.
    if result.status == "needs_review":
        reason = f"Needs human review: {result.review_reason}"
        escalations.add(account_id, reason, "medium")
        # Req 6: log format "Auto-escalated <account_id>: <reason>".
        logger.info(f"Auto-escalated {account_id}: {reason}")
        # Req 7: agent is None because it never ran.
        return HandleResult(triage=result, agent=None, auto_escalated=True)

    # Req 3: run the agent (Task 5). The user message is the original text, a blank line,
    # then the triage result, so the agent knows what kind of case it's handling.
    prompt = f"{message}\n\nTriage: category={result.category}, urgency={result.urgency}"
    agent_result = run_agent(llm, registry, prompt)

    auto_escalated = False

    # Req 4: the safety net. We don't trust the model to escalate risky cases, so the rule lives in code
    # and runs AFTER the agent, whatever the agent did.
    # Req 5: `not escalations.for_account(...)` means we never escalate an account twice. It also covers
    # the case where the agent already escalated via its escalate_to_human tool during run_agent.
    if (result.category == "fraud" or result.needs_escalation) and not escalations.for_account(account_id):
        if result.category == "fraud":
            # Req 4: fraud is always high priority.
            reason, priority = "Automatic: suspected fraud", "high"
        else:
            # Req 4: flagged by triage, so use triage's own urgency as the priority ("medium" if missing).
            reason, priority = "Automatic: flagged for escalation by triage", result.urgency or "medium"
        escalations.add(account_id, reason, priority)
        # Req 6: log every automatic escalation at INFO.
        logger.info(f"Auto-escalated {account_id}: {reason}")
        auto_escalated = True

    # Req 7: return the triage result, the agent result, and whether the code escalated.
    return HandleResult(triage=result, agent=agent_result, auto_escalated=auto_escalated)

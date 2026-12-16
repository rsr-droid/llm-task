"""One message end to end: triage, the agent, then escalation rules in code (Task 5)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from typing import Any

from triage.agent import RunSummary, run_agent  # noqa: F401  (for your code)
from triage.bank import EscalationLog
from triage.classify import triage  # noqa: F401  (for your code)
from triage.config import Settings
from triage.models import TriageResult
from triage.options import build_options  # noqa: F401  (for your code)
from triage.tools import ToolRegistry

logger = logging.getLogger(__name__)


@dataclass
class HandleResult:
    triage: TriageResult
    agent: RunSummary | None
    auto_escalated: bool


async def handle_message(
    message_id: str,
    message: str,
    registry: ToolRegistry,
    escalations: EscalationLog,
    settings: Settings,
    audit_log: list[dict[str, Any]] | None = None,
) -> HandleResult:
    result = await triage(message_id, message,settings)    
    account = result.account_id or "UNKNOWN"
    if result.status == "needs_review":
        escalations.add(account, f"Needs human review: {result.review_reason}", "medium")
        return HandleResult(result, None, False)
    prompt = f"{message}\n\nTriage: category={result.category}, urgency={result.urgency}"
    agent = await run_agent(prompt, build_options(registry, settings, audit_log))
    auto = False
    if (result.category == "fraud" or result.needs_escalation) and not escalations.for_account(account):
        if result.category == "fraud":
            reason, priority = f"Automatic: suspected fraud", "high"
        else:
            reason, priority = "Automatic: flagged for escalation by triage", result.urgency
        escalations.add(account, reason, priority)
        logger.info(f"Auto-escalated {account}: {reason}")
        auto = True
    return HandleResult(result, agent, auto)


"""The end-to-end flow for one message: triage, agent, then the escalation rules (Task 7)."""

from __future__ import annotations

import logging
from dataclasses import dataclass

from triage.agent import AgentResult
from triage.bank import EscalationLog
from triage.llm import LLMClient
from triage.models import TriageResult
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
    raise NotImplementedError("Task 7: see TASKS.md")

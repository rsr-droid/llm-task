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
    raise NotImplementedError("Task 5: see TASKS.md")

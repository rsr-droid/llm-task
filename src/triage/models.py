"""Data models shared across the service."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

Category = Literal["fraud", "card_issue", "payments", "account_access", "complaint", "general_enquiry"]
Urgency = Literal["low", "medium", "high"]
CATEGORIES: tuple[str, ...] = ("fraud", "card_issue", "payments", "account_access", "complaint", "general_enquiry")


class TriageOutput(BaseModel):
    """What the model returns for one customer message."""

    category: Category
    urgency: Urgency
    account_id: str | None = Field(description="The ID on the 'Account:' line, or null")
    summary: str = Field(description="One plain-English sentence")
    needs_escalation: bool


class TriageResult(BaseModel):
    """What the service stores for one customer message."""

    message_id: str
    status: Literal["triaged", "needs_review"]
    category: Category | None = None
    urgency: Urgency | None = None
    account_id: str | None = None
    summary: str = ""
    needs_escalation: bool = False
    review_reason: str | None = None


class JudgeVerdict(BaseModel):
    """An LLM judge's verdict on one reply."""

    passed: bool
    score: int = Field(ge=0, le=5)
    reasons: str
    error: str | None = None

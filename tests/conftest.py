import os

import pytest

from tests.fake_anthropic import FakeAnthropic
from triage.bank import BankData, EscalationLog
from triage.config import Settings
from triage.llm import LLMClient
from triage.tools import build_registry

TEST_SETTINGS = Settings(model="claude-fake", judge_model="claude-fake-judge", max_tokens=500)


@pytest.fixture
def fake() -> FakeAnthropic:
    """The fake API server. Queue responses with fake.queue(...); inspect fake.requests afterwards."""
    return FakeAnthropic()


@pytest.fixture
def llm(fake: FakeAnthropic) -> LLMClient:
    """An LLMClient wired to the fake server."""
    return LLMClient(client=fake.client(), settings=TEST_SETTINGS)


@pytest.fixture
def bank() -> BankData:
    return BankData.load()


@pytest.fixture
def escalations() -> EscalationLog:
    return EscalationLog()


@pytest.fixture
def registry(bank: BankData, escalations: EscalationLog):
    return build_registry(bank, escalations)


def pytest_collection_modifyitems(config, items):
    if os.getenv("ANTHROPIC_API_KEY"):
        return
    skip = pytest.mark.skip(reason="ANTHROPIC_API_KEY is not set (add it to .env to run live tests)")
    for item in items:
        if "live" in item.keywords:
            item.add_marker(skip)

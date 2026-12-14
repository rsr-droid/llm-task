import os

import pytest

from tests.fake_sdk import FakeRun
from triage.bank import BankData, EscalationLog
from triage.config import Settings
from triage.tools import build_registry

TEST_SETTINGS = Settings(model="claude-fake", judge_model="claude-fake-judge")


@pytest.fixture
def fake_run(monkeypatch) -> FakeRun:
    """Replaces triage.runner.run. Queue replies with fake_run.add(...); inspect fake_run.calls afterwards."""
    fake = FakeRun()
    monkeypatch.setattr("triage.runner.run", fake)
    return fake


@pytest.fixture
def settings() -> Settings:
    return TEST_SETTINGS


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

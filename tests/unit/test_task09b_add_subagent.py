"""Task 9b: add a subagent of your own"""

from pathlib import Path

from tests.conftest import TEST_SETTINGS
from triage.prompts import render_prompt
from triage.subagents import SUBAGENTS, build_agent_definitions, build_orchestrator_options

PROMPTS = Path(__file__).resolve().parents[2] / "src" / "triage" / "prompts"


def spec():
    matches = [s for s in SUBAGENTS if s.name == "disputes-specialist"]
    assert matches, "add a SubagentSpec named disputes-specialist to SUBAGENTS"
    return matches[0]


def test_the_new_subagent_comes_after_the_existing_two():
    assert [s.name for s in SUBAGENTS] == ["fraud-investigator", "card-specialist", "disputes-specialist"]


def test_its_tools_are_read_only():
    disputes = build_agent_definitions()["disputes-specialist"]
    assert disputes.tools == ["mcp__bank__lookup_account", "mcp__bank__get_recent_transactions"]
    assert disputes.model == "haiku"
    assert disputes.maxTurns == 3


def test_its_description_says_when_to_use_it_and_when_not():
    description = spec().description.lower()
    assert "disput" in description
    assert "fraud" in description, "say which cases belong to the fraud investigator instead"


def test_it_has_its_own_prompt_file():
    path = PROMPTS / "subagent_disputes_specialist.txt"
    assert path.exists(), f"write {path.name}"
    assert spec().prompt_name == "subagent_disputes_specialist"
    assert build_agent_definitions()["disputes-specialist"].prompt == render_prompt("subagent_disputes_specialist")
    assert len(path.read_text().split()) >= 30, "a sentence or two isn't enough for a subagent's prompt"


def test_the_orchestrator_prompt_mentions_disputes():
    assert "disput" in render_prompt("orchestrator_system").lower()


def test_the_orchestrator_can_use_it(registry):
    options = build_orchestrator_options(registry, TEST_SETTINGS)
    assert "disputes-specialist" in options.agents

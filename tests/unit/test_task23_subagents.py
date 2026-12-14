"""Task 23: an orchestrator that delegates to subagents (Messages API)"""

import json

import pytest

from tests.fake_anthropic import text_response, tool_use_response
from triage.prompts import render_prompt
from triage.subagents import SUBAGENTS, SubagentSpec, run_orchestrator, subagent_registry
from triage.tools import ToolError

INVESTIGATOR = SubagentSpec(
    name="fraud-investigator",
    description="Investigates possibly unauthorised payments.",
    prompt_name="subagent_fraud_investigator",
    tools=["lookup_account", "get_recent_transactions"],
    max_turns=3,
)
TASK = "ACC-1001: the customer says two LUXEWATCH payments weren't theirs. Which look unauthorised?"
REPORT = "Two payments of £899 to LUXEWATCH LTD on 2 Dec look unauthorised: new merchant, unusual amount."


def tool_names(request):
    return [tool["name"] for tool in request["tools"]]


def delegation(agent="fraud-investigator", task=TASK):
    return tool_use_response(("delegate", {"agent": agent, "task": task}))


def test_subagent_registry_keeps_only_its_tools(registry):
    assert subagent_registry(registry, INVESTIGATOR).names() == ["lookup_account", "get_recent_transactions"]


@pytest.mark.parametrize("forbidden", ["escalate_to_human", "delegate"])
def test_subagents_cant_escalate_or_delegate(registry, forbidden):
    spec = SubagentSpec("x", "x", "subagent_fraud_investigator", ["lookup_account", forbidden])
    with pytest.raises(ValueError):
        subagent_registry(registry, spec)


def test_unknown_tool_in_a_spec(registry):
    with pytest.raises(ToolError):
        subagent_registry(registry, SubagentSpec("x", "x", "subagent_fraud_investigator", ["no_such_tool"]))


def test_the_given_subagents_are_safe():
    assert [spec.name for spec in SUBAGENTS] == ["fraud-investigator", "card-specialist"]
    for spec in SUBAGENTS:
        assert not {"escalate_to_human", "delegate"} & set(spec.tools)
        render_prompt(spec.prompt_name)


def test_main_agent_gets_every_tool_plus_delegate(fake, llm, registry):
    fake.queue(text_response("Hello."))
    run_orchestrator(llm, registry, "Hi", specs=[INVESTIGATOR])
    request = fake.requests[0]
    assert tool_names(request) == registry.names() + ["delegate"]
    assert request["system"] == render_prompt("orchestrator_system")
    delegate = request["tools"][-1]
    assert delegate["input_schema"]["properties"]["agent"]["enum"] == ["fraud-investigator"]
    assert delegate["input_schema"]["required"] == ["agent", "task"]
    assert "Investigates possibly unauthorised payments." in delegate["description"]


def test_subagent_runs_on_a_fresh_conversation_with_its_own_tools(fake, llm, registry):
    fake.queue(
        delegation(),
        tool_use_response(("get_recent_transactions", {"account_id": "ACC-1001"})),
        text_response(REPORT),
        text_response("I've checked your payments and escalated this to our fraud team."),
    )
    result = run_orchestrator(llm, registry, "Account ACC-1001: I didn't make two payments.", specs=[INVESTIGATOR])
    main_1, sub_1, sub_2, main_2 = fake.requests
    assert sub_1["system"] == render_prompt("subagent_fraud_investigator")
    assert sub_1["messages"] == [{"role": "user", "content": TASK}]
    assert tool_names(sub_1) == tool_names(sub_2) == ["lookup_account", "get_recent_transactions"]
    assert tool_names(main_2) == tool_names(main_1)
    assert result.text == "I've checked your payments and escalated this to our fraud team."


def test_main_agent_sees_only_the_report(fake, llm, registry):
    fake.queue(
        delegation(),
        tool_use_response(("get_recent_transactions", {"account_id": "ACC-1001"})),
        text_response(REPORT),
        text_response("Done."),
    )
    run_orchestrator(llm, registry, "Account ACC-1001: I didn't make two payments.", specs=[INVESTIGATOR])
    main_2 = fake.requests[3]
    tool_result = main_2["messages"][-1]["content"][0]
    assert json.loads(tool_result["content"]) == {"agent": "fraud-investigator", "report": REPORT}
    assert not tool_result.get("is_error")
    assert "get_recent_transactions" not in json.dumps(main_2["messages"])


def test_runs_are_recorded_with_their_tokens(fake, llm, registry):
    fake.queue(
        delegation(),
        tool_use_response(("lookup_account", {"account_id": "ACC-1001"})),
        text_response(REPORT),
        text_response("Done."),
    )
    result = run_orchestrator(llm, registry, "Account ACC-1001: two payments I didn't make.", specs=[INVESTIGATOR])
    [run] = result.subagent_runs
    assert (run.agent, run.task, run.result.text, run.result.turns) == ("fraud-investigator", TASK, REPORT, 2)
    assert (run.input_tokens, run.output_tokens) == (40 + 25, 30 + 15)
    assert (llm.usage.calls, llm.usage.input_tokens) == (4, 40 + 40 + 25 + 25)
    assert result.main.turns == 2


def test_a_subagent_that_runs_out_of_turns_is_an_error_result(fake, llm, registry):
    spec = SubagentSpec("fraud-investigator", "d", "subagent_fraud_investigator", INVESTIGATOR.tools, max_turns=2)
    fake.queue(
        delegation(),
        tool_use_response(("lookup_account", {"account_id": "ACC-1001"})),
        tool_use_response(("get_recent_transactions", {"account_id": "ACC-1001"})),
        text_response("Sorry, I couldn't finish checking. I've escalated this."),
    )
    result = run_orchestrator(llm, registry, "Account ACC-1001: two payments I didn't make.", specs=[spec])
    tool_result = fake.requests[3]["messages"][-1]["content"][0]
    assert tool_result["is_error"] is True
    assert tool_result["content"] == "fraud-investigator did not finish within 2 turns"
    assert result.subagent_runs[0].result.stop_reason == "max_turns"


def test_bad_delegations_are_errors_not_crashes(fake, llm, registry):
    fake.queue(delegation(task="   "), delegation(agent="lawyer"), text_response("Let me help directly."))
    result = run_orchestrator(llm, registry, "Help", specs=[INVESTIGATOR])
    errors = [fake.requests[i]["messages"][-1]["content"][0] for i in (1, 2)]
    assert [(e["is_error"], e["content"]) for e in errors] == [
        (True, "task must not be empty"),
        (True, "Unknown subagent: lawyer"),
    ]
    assert len(fake.requests) == 3
    assert result.subagent_runs == []

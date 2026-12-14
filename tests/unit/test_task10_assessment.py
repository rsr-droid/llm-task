"""Task 10: structured output from an agent that uses tools and subagents"""

from claude_agent_sdk import AssistantMessage, ResultMessage, ToolUseBlock

from tests.conftest import TEST_SETTINGS
from triage.assessment import CaseAssessment, assess_case, build_assessment_options, read_assessment
from triage.subagents import build_orchestrator_options

GOOD = {
    "category": "fraud",
    "account_id": "ACC-1001",
    "suspicious_payments": ["2026-12-02 LUXEWATCH LTD £899", "2026-12-02 LUXEWATCH LTD £899"],
    "recommended_action": "escalate",
    "summary": "Two payments the customer says they didn't make.",
}


def result(**overrides):
    fields = dict(
        subtype="success",
        duration_ms=1,
        duration_api_ms=1,
        is_error=False,
        num_turns=3,
        session_id="s1",
        total_cost_usd=0.002,
        result="",
        structured_output=GOOD,
    )
    fields.update(overrides)
    return ResultMessage(**fields)


TOOLS = AssistantMessage(
    content=[
        ToolUseBlock(id="t1", name="mcp__bank__get_recent_transactions", input={"account_id": "ACC-1001"}),
        ToolUseBlock(id="t2", name="StructuredOutput", input=GOOD),
    ],
    model="claude-fake",
)


def test_options_add_the_schema(registry):
    base = build_orchestrator_options(registry, TEST_SETTINGS)
    options = build_assessment_options(registry, TEST_SETTINGS)
    assert options.output_format == {"type": "json_schema", "schema": CaseAssessment.model_json_schema()}
    assert options.allowed_tools == base.allowed_tools
    assert options.permission_mode == base.permission_mode


def test_a_valid_result_becomes_a_case_assessment():
    run = read_assessment([TOOLS, result()])
    assert run.error is None
    assert run.assessment == CaseAssessment(**GOOD)
    assert run.tool_calls == ["mcp__bank__get_recent_transactions"]


def test_failures_say_why():
    assert read_assessment([TOOLS]).error == "no_result"
    retries = read_assessment([result(subtype="error_max_structured_output_retries", structured_output=None)])
    assert retries.error == "error_max_structured_output_retries"
    assert read_assessment([result(is_error=True)]).error == "is_error"
    assert read_assessment([result(structured_output=None)]).error == "missing_output"
    assert read_assessment([result(structured_output={**GOOD, "category": "mortgage"})]).error == ("invalid_output")
    assert read_assessment([TOOLS]).assessment is None


async def test_assess_case_uses_the_runner(fake_run, registry):
    fake_run.add([TOOLS, result()])
    run = await assess_case("Account: ACC-1001\nTwo payments I didn't make", registry, TEST_SETTINGS)
    assert run.assessment.recommended_action == "escalate"
    prompt, options = fake_run.calls[0]
    assert options.output_format["schema"] == CaseAssessment.model_json_schema()
    assert "fraud-investigator" in options.agents

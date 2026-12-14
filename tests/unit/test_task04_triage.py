"""Task 4: triage with structured output"""

from tests.fake_sdk import result, tool_call
from triage.classify import read_structured, triage, triage_options
from triage.models import TriageOutput
from triage.prompts import render_prompt

FRAUD = {
    "category": "fraud",
    "urgency": "high",
    "account_id": "ACC-1001",
    "summary": "Two payments the customer didn't make.",
    "needs_escalation": True,
}


def test_triage_options(settings):
    options = triage_options(settings)
    assert options.output_format == {"type": "json_schema", "schema": TriageOutput.model_json_schema()}
    assert (options.tools, options.allowed_tools, options.permission_mode) == ([], [], "dontAsk")
    assert options.setting_sources == []
    assert options.system_prompt == render_prompt("triage_system_v1")
    assert options.model == "claude-fake"
    assert options.max_turns == 3


def test_read_structured_reasons():
    assert read_structured([], TriageOutput) == (None, "no_result")
    retries = result(None, subtype="error_max_structured_output_retries", is_error=True)
    assert read_structured([retries], TriageOutput) == (None, "error_max_structured_output_retries")
    assert read_structured([result(is_error=True, structured_output=FRAUD)], TriageOutput) == (None, "is_error")
    assert read_structured([result()], TriageOutput) == (None, "missing_output")
    bad = result(structured_output={**FRAUD, "category": "mortgage"})
    assert read_structured([bad], TriageOutput) == (None, "invalid_output")
    assert read_structured([result(structured_output=FRAUD)], TriageOutput) == (TriageOutput(**FRAUD), None)


async def test_triage_a_message(fake_run, settings):
    fake_run.add([tool_call("StructuredOutput", **FRAUD), result(structured_output=FRAUD)])
    triaged = await triage("msg-001", "Account: ACC-1001\nTwo payments I didn't make", settings)
    assert triaged.model_dump() == {"message_id": "msg-001", "status": "triaged", "review_reason": None, **FRAUD}
    prompt, options = fake_run.calls[0]
    assert prompt == "Account: ACC-1001\nTwo payments I didn't make"
    assert options.output_format["schema"] == TriageOutput.model_json_schema()


async def test_bad_output_goes_to_review(fake_run, settings):
    fake_run.add([result(structured_output={"category": "mortgage"})])
    triaged = await triage("msg-002", "Hello", settings, prompt_name="triage_system_v1")
    assert (triaged.status, triaged.review_reason, triaged.category) == ("needs_review", "invalid_output", None)

"""Task 3: triage and triage_and_store"""

import anthropic
import pytest

from tests.fake_anthropic import error_response, json_response, text_response
from triage.classify import triage, triage_and_store
from triage.prompts import render_prompt
from triage.repository import TriageRepository

GOOD = {
    "category": "fraud",
    "urgency": "high",
    "account_id": "ACC-1001",
    "summary": "Customer reports two card payments they didn't make.",
    "needs_escalation": True,
}


def test_returns_triaged_result(fake, llm):
    fake.queue(json_response(GOOD))
    result = triage(llm, "msg-001", "Account: ACC-1001\nTwo payments I didn't make")
    assert result.status == "triaged"
    assert result.model_dump(include=set(GOOD)) == GOOD
    assert result.message_id == "msg-001"


def test_uses_structured_output_with_the_schema(fake, llm):
    fake.queue(json_response(GOOD))
    triage(llm, "msg-001", "text")
    request = fake.requests[0]
    schema = request["output_config"]["format"]["schema"]
    assert request["output_config"]["format"]["type"] == "json_schema"
    assert set(schema["required"]) == set(GOOD)
    assert request["system"] == render_prompt("triage_system_v1")
    assert request["messages"] == [{"role": "user", "content": "text"}]


def test_prompt_name_selects_the_system_prompt(fake, llm):
    fake.queue(json_response(GOOD))
    triage(llm, "msg-001", "text", prompt_name="triage_system_v2")
    assert fake.requests[0]["system"] == render_prompt("triage_system_v2")


def test_invalid_json_goes_to_review(fake, llm):
    fake.queue(json_response("Sorry, I can't classify that."))
    result = triage(llm, "msg-002", "text")
    assert (result.status, result.review_reason) == ("needs_review", "invalid_output")


def test_out_of_schema_value_goes_to_review(fake, llm):
    fake.queue(json_response({**GOOD, "category": "mortgage"}))
    assert triage(llm, "msg-003", "text").review_reason == "invalid_output"


def test_refusal_goes_to_review(fake, llm):
    fake.queue(text_response("I can't help with that.", stop_reason="refusal"))
    result = triage(llm, "msg-004", "text")
    assert result.status == "needs_review"
    assert result.review_reason in ("invalid_output", "stop_reason=refusal")


def test_truncated_output_goes_to_review(fake, llm):
    fake.queue(text_response('{"category": "fraud", "urg', stop_reason="max_tokens"))
    assert triage(llm, "msg-006", "text").status == "needs_review"


def test_usage_is_recorded(fake, llm):
    fake.queue(json_response(GOOD))
    triage(llm, "msg-001", "text")
    assert llm.usage.calls == 1


def test_api_errors_are_not_swallowed(fake, llm):
    fake.queue(error_response(401, "authentication_error"))
    with pytest.raises(anthropic.AuthenticationError):
        triage(llm, "msg-005", "text")


def test_triage_and_store_saves_the_result(fake, llm):
    repo = TriageRepository()
    fake.queue(json_response(GOOD))
    result = triage_and_store(llm, repo, "msg-001", "text")
    assert repo.get("msg-001") == result

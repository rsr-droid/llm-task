"""Task 24: async batch triage with a concurrency limit and a cost report"""

import json
import logging

import pytest

from tests.conftest import TEST_SETTINGS
from tests.fake_anthropic import error_response, json_response
from triage.batch import BatchItem, BatchReport, estimate_cost, format_batch_report, triage_batch
from triage.config import Settings


def responder(body):
    """Classify by the message text, so it doesn't matter which request arrives first."""
    text = body["messages"][0]["content"]
    category = "fraud" if "didn't make" in text else "general_enquiry"
    return json_response(
        {"category": category, "urgency": "low", "account_id": None, "summary": text, "needs_escalation": False}
    )


MESSAGES = [(f"m{i}", "payments I didn't make" if i % 2 else "branch hours") for i in range(6)]
HAIKU = Settings(model="claude-haiku-5-5", max_tokens=500)


async def test_results_keep_input_order(fake):
    fake.queue(*[responder] * 6)
    report = await triage_batch(fake.async_client(), HAIKU, MESSAGES, max_concurrency=3)
    assert [item.message_id for item in report.items] == [m[0] for m in MESSAGES]
    assert [item.result.category for item in report.items] == ["general_enquiry", "fraud"] * 3


async def test_never_more_than_max_concurrency_in_flight(fake):
    fake.queue(*[responder] * 6)
    await triage_batch(fake.async_client(delay=0.02), HAIKU, MESSAGES, max_concurrency=2)
    assert fake.max_in_flight == 2


async def test_one_failure_does_not_stop_the_rest(fake, caplog):
    fake.queue(responder, error_response(500, "api_error"), responder)
    with caplog.at_level(logging.WARNING):
        report = await triage_batch(fake.async_client(), HAIKU, MESSAGES[:3], max_concurrency=1)
    assert "Failed m1: InternalServerError" in caplog.messages
    assert report.failed == 1
    assert report.items[1].error.startswith("InternalServerError")
    assert report.items[0].result is not None and report.items[2].result is not None


async def test_bad_output_goes_to_review(fake):
    fake.queue(json_response("nonsense"))
    report = await triage_batch(fake.async_client(), HAIKU, MESSAGES[:1])
    assert report.items[0].result.status == "needs_review"


async def test_tokens_and_cost(fake):
    fake.queue(*[responder] * 2)
    report = await triage_batch(fake.async_client(), HAIKU, MESSAGES[:2])
    assert (report.input_tokens, report.output_tokens) == (50, 30)
    assert report.cost_usd == pytest.approx((50 * 0.10 + 30 * 0.50) / 1_000_000)


async def test_uses_structured_output(fake):
    fake.queue(responder)
    await triage_batch(fake.async_client(), HAIKU, MESSAGES[:1])
    assert fake.requests[0]["output_config"]["format"]["type"] == "json_schema"
    assert json.dumps(fake.requests[0]["messages"]) == json.dumps([{"role": "user", "content": "branch hours"}])


async def test_concurrency_must_be_positive(fake):
    with pytest.raises(ValueError):
        await triage_batch(fake.async_client(), TEST_SETTINGS, MESSAGES, max_concurrency=0)


def test_estimate_cost_unknown_model():
    assert estimate_cost("claude-sonnet-5-5", 1_000_000, 100_000) == pytest.approx(3.0)
    with pytest.raises(ValueError, match="No price for model claude-fake"):
        estimate_cost("claude-fake", 1, 1)


def test_format_batch_report():
    report = BatchReport(
        items=[BatchItem("a"), BatchItem("b", error="InternalServerError: boom"), BatchItem("c")],
        input_tokens=1200,
        output_tokens=340,
        cost_usd=0.00029,
    )
    assert (
        format_batch_report(report)
        == "Triaged 2 of 3 messages (1 failed)\nTokens: 1200 in, 340 out\nEstimated cost: $0.0003"
    )

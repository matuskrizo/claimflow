"""Tests the Claude adapter against a fake HTTP transport: no network, no API key, no cost.

We check what we send (model, system prompt, JSON schema) and what we do with the answer
(parsing into Pydantic, token usage -> cost, error handling).
"""

import json

import anthropic
import httpx2 as httpx  # the Anthropic SDK v2 uses httpx2
import pytest

from claimflow.llm.anthropic_client import AnthropicLLM
from claimflow.llm.base import LLMError
from claimflow.schemas import ClaimClassification

ANSWER = {
    "line_of_business": "motor",
    "urgency": "normal",
    "fraud_signals": [],
    "rationale": "Parking collision.",
    "confidence": 0.93,
}


def fake_client(captured: list, *, stop_reason="end_turn", status=200, text=None):
    def handler(request: httpx.Request) -> httpx.Response:
        captured.append(json.loads(request.content))
        if status != 200:
            return httpx.Response(status, json={"type": "error", "error": {
                "type": "api_error", "message": "boom"}})  # fmt: skip
        return httpx.Response(
            200,
            json={
                "id": "msg_1",
                "type": "message",
                "role": "assistant",
                "model": "claude-haiku-5-5",
                "content": [{"type": "text", "text": text or json.dumps(ANSWER)}],
                "stop_reason": stop_reason,
                "stop_sequence": None,
                "usage": {"input_tokens": 1000, "output_tokens": 200},
            },
        )

    return anthropic.Anthropic(
        api_key="test",
        max_retries=0,
        http_client=httpx.Client(transport=httpx.MockTransport(handler)),
    )


def test_structured_call_sends_schema_and_parses_answer():
    captured: list = []
    llm = AnthropicLLM(api_key="test", client=fake_client(captured))

    resp = llm.structured(
        system="SYSTEM", user="<document>x</document>", schema=ClaimClassification,
        model="claude-haiku-5-5",
    )  # fmt: skip

    body = captured[0]
    assert body["model"] == "claude-haiku-5-5"
    assert body["system"] == "SYSTEM"
    assert body["output_config"]["format"]["type"] == "json_schema"
    assert "line_of_business" in json.dumps(body["output_config"]["format"]["schema"])

    assert isinstance(resp.output, ClaimClassification)
    assert resp.output.confidence == 0.93
    assert (resp.input_tokens, resp.output_tokens) == (1000, 200)
    # Haiku 5.5: $0.10 / MTok in, $0.50 / MTok out
    assert resp.cost_usd == pytest.approx(1000 * 0.10 / 1e6 + 200 * 0.50 / 1e6)


def test_truncated_output_raises():
    llm = AnthropicLLM(api_key="t", client=fake_client([], stop_reason="max_tokens"))
    with pytest.raises(LLMError, match="orezaný"):
        llm.structured(system="s", user="u", schema=ClaimClassification, model="claude-haiku-5-5")


def test_api_error_becomes_llm_error():
    llm = AnthropicLLM(api_key="t", client=fake_client([], status=500))
    with pytest.raises(LLMError):
        llm.structured(system="s", user="u", schema=ClaimClassification, model="claude-haiku-5-5")


def test_api_key_whitespace_is_stripped(monkeypatch):
    # A key pasted with a trailing newline breaks the HTTP header ("Connection error" on Azure).
    from claimflow.config import Settings
    from claimflow.llm import build_llm

    seen = {}
    monkeypatch.setattr(
        "claimflow.llm.anthropic_client.anthropic.Anthropic",
        lambda **kw: seen.update(kw) or object(),
    )
    build_llm(Settings(llm_provider="anthropic", ANTHROPIC_API_KEY=" sk-ant-test\n"))

    assert seen["api_key"] == "sk-ant-test"


def test_cut_off_json_is_reported_as_truncated_not_crash():
    # Seen on Azure: thinking used up max_tokens, the JSON stopped mid-object and the SDK's
    # parser raised a pydantic ValidationError that crashed the request instead of a clean error.
    cut = '{"line_of_business": "motor", "urgency": "nor'
    llm = AnthropicLLM(api_key="t", client=fake_client([], stop_reason="max_tokens", text=cut))
    with pytest.raises(LLMError, match="orezaný"):
        llm.structured(system="s", user="u", schema=ClaimClassification, model="claude-haiku-5-5")


def test_invalid_json_becomes_llm_error():
    llm = AnthropicLLM(api_key="t", client=fake_client([], text="not json"))
    with pytest.raises(LLMError, match="neplatný"):
        llm.structured(system="s", user="u", schema=ClaimClassification, model="claude-haiku-5-5")


def test_default_output_budget_leaves_room_for_thinking():
    # Current models think by default and thinking counts toward max_tokens; 2048 was too little
    # for long claims with full-sentence quotes.
    from claimflow.config import Settings

    assert Settings().max_output_tokens >= 16000

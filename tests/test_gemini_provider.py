"""Gemini adapter tests. The fake client is HAND-WRITTEN from Google's published docs, not recorded
API output: these tests check our mapping, throttling and error handling, not that the real API
accepts the requests (scripts/gemini_smoke.py checks that with three real requests)."""
from __future__ import annotations

from types import SimpleNamespace

import pytest

from vista.copilot.gemini import GeminiProvider, build_gemini_provider, classify_error
from vista.copilot.provider import ProviderError, QuotaExhaustedError
from vista.copilot.types import Message, ToolCall, ToolSpec

SPEC = ToolSpec("get_race_state", "State of the race", {"type": "object", "properties": {}})


def interaction(iid: str, text: str = "", calls: tuple[tuple[str, str, dict], ...] = ()):
    steps = [SimpleNamespace(type="function_call", id=i, name=n, arguments=a) for i, n, a in calls]
    return SimpleNamespace(
        id=iid, steps=steps, output_text=text,
        usage=SimpleNamespace(total_input_tokens=10, total_output_tokens=5),
    )


class FakeError(Exception):
    def __init__(self, message: str, code: int | None = None):
        super().__init__(message)
        self.code = code


class FakeClient:
    """Plays back scripted outcomes (interactions or exceptions) and records every request."""

    def __init__(self, outcomes):
        self.outcomes = list(outcomes)
        self.requests: list[dict] = []
        self.interactions = SimpleNamespace(create=self._create)

    def _create(self, **kwargs):
        self.requests.append(kwargs)
        outcome = self.outcomes.pop(0)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


class Clock:
    def __init__(self):
        self.now = 0.0
        self.sleeps: list[float] = []

    def time(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds


def provider(outcomes, **kw):
    clock = Clock()
    client = FakeClient(outcomes)
    p = GeminiProvider(client, "test-model", sleep=clock.sleep, clock=clock.time, **kw)
    return p, client, clock


QUESTION = [Message("system", "SYS"), Message("user", "Q1")]


def test_first_request_sends_the_question_the_system_text_and_tool_declarations():
    p, client, _ = provider([interaction("i1", "hello")])
    out = p.complete(QUESTION, [SPEC])
    req = client.requests[0]
    assert req["model"] == "test-model"
    assert req["input"] == "Q1"
    assert req["system_instruction"] == "SYS"
    assert "previous_interaction_id" not in req
    assert req["tools"] == [{
        "type": "function", "name": "get_race_state", "description": "State of the race",
        "parameters": {"type": "object", "properties": {}},
    }]
    assert out.content == "hello" and out.tool_calls == ()


def test_no_tools_means_no_tools_field():
    p, client, _ = provider([interaction("i1", "x")])
    p.complete(QUESTION, [])
    assert "tools" not in client.requests[0]


def test_function_calls_are_parsed_and_results_go_back_with_the_previous_id():
    p, client, _ = provider([
        interaction("i1", calls=(("c1", "get_race_state", {"lap": 5}),)),
        interaction("i2", "P1 is ALP"),
    ])
    first = p.complete(QUESTION, [SPEC])
    assert first.tool_calls == (ToolCall("c1", "get_race_state", {"lap": 5}),)
    history = QUESTION + [
        Message("assistant", "", first.tool_calls),
        Message("tool", '{"ok": true}', tool_call_id="c1", name="get_race_state"),
    ]
    second = p.complete(history, [SPEC])
    req = client.requests[1]
    assert req["previous_interaction_id"] == "i1"
    assert req["input"] == [{
        "type": "function_result", "name": "get_race_state", "call_id": "c1",
        "result": [{"type": "text", "text": '{"ok": true}'}],
    }]
    assert req["tools"] and req["system_instruction"] == "SYS"  # sent on every request
    assert second.content == "P1 is ALP"


def test_a_guardrail_repair_request_continues_the_same_interaction():
    p, client, _ = provider([interaction("i1", "draft"), interaction("i2", "fixed")])
    p.complete(QUESTION, [SPEC])
    history = QUESTION + [Message("assistant", "draft"), Message("user", "Rewrite it.")]
    p.complete(history, [SPEC])
    assert client.requests[1]["input"] == "Rewrite it."
    assert client.requests[1]["previous_interaction_id"] == "i1"


def test_a_new_question_starts_a_fresh_interaction():
    p, client, _ = provider([interaction("i1", "a"), interaction("i2", "b")])
    p.complete(QUESTION, [])
    p.complete([Message("system", "SYS"), Message("user", "Q2")], [])
    assert client.requests[1]["input"] == "Q2"
    assert "previous_interaction_id" not in client.requests[1]


def test_tool_results_and_a_user_message_together_are_refused():
    p, _, _ = provider([interaction("i1", "x")])
    p.complete(QUESTION, [SPEC])
    bad = QUESTION + [
        Message("assistant", ""),
        Message("tool", "{}", tool_call_id="c", name="t"),
        Message("user", "also this"),
    ]
    with pytest.raises(ProviderError):
        p.complete(bad, [SPEC])


def test_calls_are_spaced_by_the_minimum_interval():
    p, _, clock = provider([interaction("i1", "a"), interaction("i2", "b")], min_interval_s=4.5)
    p.complete(QUESTION, [])
    p.complete([Message("system", "SYS"), Message("user", "Q2")], [])
    assert clock.sleeps and clock.sleeps[0] == pytest.approx(4.5)


def test_usage_and_request_counts_are_tracked():
    p, _, _ = provider([interaction("i1", "a")])
    p.complete(QUESTION, [])
    assert (p.requests, p.input_tokens, p.output_tokens) == (1, 10, 5)


def test_daily_quota_stops_the_run_without_retrying():
    p, client, clock = provider([FakeError("quota_exceeded: daily quota", 429)])
    with pytest.raises(QuotaExhaustedError):
        p.complete(QUESTION, [])
    assert len(client.requests) == 1 and not any(s >= 30 for s in clock.sleeps)


def test_a_per_minute_limit_is_waited_out_and_retried():
    p, client, clock = provider([FakeError("rate_limit_exceeded", 429), interaction("i1", "ok")])
    assert p.complete(QUESTION, []).content == "ok"
    assert len(client.requests) == 2 and any(s >= 30 for s in clock.sleeps)


def test_a_persistent_per_minute_limit_eventually_raises():
    p, _, _ = provider([FakeError("rate_limit_exceeded", 429)] * 6)
    with pytest.raises(ProviderError):
        p.complete(QUESTION, [])


def test_a_server_hiccup_is_retried():
    p, client, _ = provider([FakeError("503 UNAVAILABLE", 503), interaction("i1", "ok")])
    assert p.complete(QUESTION, []).content == "ok"
    assert len(client.requests) == 2


def test_a_bad_request_raises_and_never_echoes_the_key():
    p, _, _ = provider([FakeError("400 invalid argument, key=SECRET123", 400)], secrets=["SECRET123"])
    with pytest.raises(ProviderError) as info:
        p.complete(QUESTION, [])
    assert "SECRET123" not in str(info.value) and "***" in str(info.value)


@pytest.mark.parametrize(("message", "code", "kind"), [
    ("quota_exceeded", 429, "daily"),
    ("You have exceeded your daily quota", None, "daily"),
    ("rate_limit_exceeded", 429, "rate"),
    ("RESOURCE_EXHAUSTED", 429, "rate"),
    ("UNAVAILABLE", 503, "transient"),
    ("invalid argument", 400, "fatal"),
])
def test_error_classification(message, code, kind):
    assert classify_error(FakeError(message, code)) == kind


def test_the_factory_explains_a_missing_key(monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    with pytest.raises(ProviderError, match="GEMINI_API_KEY"):
        build_gemini_provider()


def failed(iid: str = "f1", code: str = "malformed_tool_call"):
    return SimpleNamespace(
        id=iid, status="failed", steps=None, output_text="",
        errors=[SimpleNamespace(code=code, message="Model generated invalid JSON syntax")],
        usage=SimpleNamespace(total_input_tokens=10, total_output_tokens=0),
    )


def test_a_failed_interaction_is_retried_and_a_later_success_is_used():
    p, client, clock = provider([failed(), interaction("i1", "ok")])
    assert p.complete(QUESTION, []).content == "ok"
    assert len(client.requests) == 2 and clock.sleeps  # waited before the retry


def test_a_persistently_failed_interaction_raises_with_its_code_and_never_returns_empty_text():
    p, client, _ = provider([failed()] * 5)
    with pytest.raises(ProviderError, match="malformed_tool_call"):
        p.complete(QUESTION, [])
    assert len(client.requests) == 3  # one try and two retries


def test_a_reply_with_no_text_and_no_tool_call_is_an_error_not_an_answer():
    p, _, _ = provider([interaction("i1", "   ")])
    with pytest.raises(ProviderError, match="empty reply"):
        p.complete(QUESTION, [])


def test_a_reply_that_is_only_a_tool_call_is_still_fine():
    p, _, _ = provider([interaction("i1", "", (("c1", "get_race_state", {}),))])
    assert p.complete(QUESTION, [SPEC]).tool_calls[0].name == "get_race_state"

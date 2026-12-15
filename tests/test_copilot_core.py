"""Copilot core types, scripted provider and trace record/replay. No network, no real model."""
import json

import pytest

from vista.copilot.provider import ProviderExhaustedError, ScriptedProvider
from vista.copilot.trace import ReplayProvider, ReplayTools, Step, Trace
from vista.copilot.types import Message, ProviderResponse, ToolCall, ToolResult


def test_tool_result_json_is_stable_and_carries_errors():
    ok = ToolResult(ok=True, data={"b": 2, "a": 1})
    assert json.loads(ok.to_json()) == {"ok": True, "data": {"a": 1, "b": 2}}
    assert ok.to_json() == ToolResult(ok=True, data={"a": 1, "b": 2}).to_json()
    bad = ToolResult(ok=False, error="boom")
    assert json.loads(bad.to_json())["error"] == "boom"


def test_scripted_provider_returns_in_order_records_calls_and_runs_out():
    p = ScriptedProvider([ProviderResponse(content="one"), ProviderResponse(content="two")])
    msgs = [Message(role="user", content="hi")]
    assert p.complete(msgs, []).content == "one"
    assert p.complete(msgs, []).content == "two"
    assert len(p.calls) == 2 and p.is_mock
    with pytest.raises(ProviderExhaustedError):
        p.complete(msgs, [])


def _trace() -> Trace:
    t = Trace()
    call = {"id": "c1", "name": "get_race_state", "arguments": {"lap": 3}}
    t.add(Step("provider", "scripted", {"n_messages": 1}, {"content": "", "tool_calls": [call]}, 0.01))
    t.add(Step("tool", "get_race_state", {"lap": 3}, {"ok": True, "data": {"leader": "ALP"}}, 0.002))
    t.add(Step("provider", "scripted", {"n_messages": 3}, {"content": "ALP leads.", "tool_calls": []}, 0.01))
    return t


def test_trace_round_trips_through_json():
    t = _trace()
    again = Trace.from_json(t.to_json())
    assert again.steps == t.steps


def test_replay_provider_returns_recorded_turns_in_order():
    p = ReplayProvider(_trace())
    first = p.complete([], [])
    assert first.tool_calls == (ToolCall("c1", "get_race_state", {"lap": 3}),)
    assert p.complete([], []).content == "ALP leads."
    with pytest.raises(RuntimeError):
        p.complete([], [])


def test_replay_tools_match_by_name_and_arguments():
    tools = ReplayTools(_trace())
    hit = tools.call("get_race_state", {"lap": 3})
    assert hit.ok and hit.data == {"leader": "ALP"}
    miss = tools.call("get_race_state", {"lap": 4})
    assert not miss.ok and "no recorded result" in (miss.error or "")

"""Agent loop tests with scripted providers and a fake tool set. No network, no real model."""
from typing import Any

import pytest

from vista.copilot.agent import (
    AgentConfig,
    ChatContext,
    CitationEvent,
    CopilotAgent,
    DoneEvent,
    TokenEvent,
    ToolCallEvent,
    ToolResultEvent,
)
from vista.copilot.provider import ScriptedProvider
from vista.copilot.trace import ReplayProvider, ReplayTools
from vista.copilot.types import ProviderResponse, ToolCall, ToolResult, ToolSpec

CTX = ChatContext(race_id="R", lap=10, driver="ALP")
STATE = {"lap": 10, "drivers": [{"driver": "ALP", "gap_to_ahead_s": 1.153}]}
RULE = {"chunks": [{"id": "2099:D5.2", "article": "D5", "title": "Safety vehicle",
                    "text": "Cars may not overtake.", "synthetic": True}]}


class FakeTools:
    def __init__(self) -> None:
        self.calls: list[tuple[str, dict[str, Any]]] = []

    def specs(self) -> list[ToolSpec]:
        return [ToolSpec("get_race_state", "state", {}), ToolSpec("search_rules", "rules", {})]

    def call(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        self.calls.append((name, arguments))
        if name == "get_race_state":
            return ToolResult(ok=True, data=STATE)
        if name == "search_rules":
            return ToolResult(ok=True, data=RULE)
        return ToolResult(ok=False, error=f"unknown tool {name!r}")


def call(cid: str, name: str, **args: Any) -> ToolCall:
    return ToolCall(cid, name, args)


def run(provider: ScriptedProvider, config: AgentConfig | None = None, tools=None):
    agent = CopilotAgent(provider, tools or FakeTools(), config or AgentConfig())
    events = list(agent.stream("What is the gap?", CTX))
    return agent, events, events[-1]


def test_supported_answer_streams_tool_events_citations_tokens_then_done():
    provider = ScriptedProvider([
        ProviderResponse(tool_calls=(call("1", "get_race_state", race_id="R", lap=10),
                                     call("2", "search_rules", query="overtake"))),
        ProviderResponse(content="ALP is 1.153 s behind on lap 10 [rule:2099:D5.2]."),
    ])
    agent, events, done = run(provider)
    kinds = [type(e).__name__ for e in events]
    assert kinds[:4] == ["ToolCallEvent", "ToolResultEvent", "ToolCallEvent", "ToolResultEvent"]
    assert kinds[-1] == "DoneEvent" and "CitationEvent" in kinds
    cite = next(e for e in events if isinstance(e, CitationEvent))
    assert cite.id == "2099:D5.2" and cite.synthetic and "overtake" in cite.text
    text = "".join(e.text for e in events if isinstance(e, TokenEvent))
    assert text == done.answer == "ALP is 1.153 s behind on lap 10 [rule:2099:D5.2]."
    assert isinstance(done, DoneEvent) and done.stop_reason == "answer" and done.violations == []
    assert done.iterations == 2 and done.is_mock
    assert all(isinstance(e, ToolResultEvent) and e.latency_s >= 0
               for e in events if isinstance(e, ToolResultEvent))
    assert isinstance(next(e for e in events if isinstance(e, ToolCallEvent)).arguments, dict)
    assert [s.kind for s in agent.last_trace.steps] == [
        "provider", "tool", "tool", "provider"]


def test_unsupported_number_gets_one_repair_then_passes():
    provider = ScriptedProvider([
        ProviderResponse(tool_calls=(call("1", "get_race_state", race_id="R", lap=10),)),
        ProviderResponse(content="ALP is 9.9 s behind."),
        ProviderResponse(content="ALP is 1.153 s behind."),
    ])
    _, _, done = run(provider)
    assert done.stop_reason == "answer" and done.iterations == 3
    repair_turn = provider.calls[2][-1]
    assert repair_turn.role == "user" and "number 9.9" in repair_turn.content


def test_still_unsupported_after_repair_abstains_without_repeating_the_claim():
    provider = ScriptedProvider([
        ProviderResponse(tool_calls=(call("1", "get_race_state", race_id="R", lap=10),)),
        ProviderResponse(content="ALP is 9.9 s behind."),
        ProviderResponse(content="Really, 9.9 s behind."),
    ])
    _, events, done = run(provider)
    assert done.stop_reason == "abstained" and "9.9" not in done.answer
    assert [v.kind for v in done.violations] == ["number"]
    assert not any(isinstance(e, CitationEvent) for e in events)


def test_a_citation_that_was_never_retrieved_is_rejected():
    provider = ScriptedProvider([
        ProviderResponse(tool_calls=(call("1", "search_rules", query="overtake"),)),
        ProviderResponse(content="Not allowed [rule:2099:D9.9]."),
        ProviderResponse(content="Still [rule:2099:D9.9]."),
    ])
    _, _, done = run(provider)
    assert done.stop_reason == "abstained" and done.violations[0].kind == "citation"


def test_no_evidence_means_abstain_unless_evidence_is_not_required():
    reply = ProviderResponse(content="It is probably fine.")
    _, _, strict = run(ScriptedProvider([reply]))
    assert strict.stop_reason == "abstained" and "No data or rules" in strict.answer
    _, _, loose = run(ScriptedProvider([reply]), AgentConfig(require_evidence=False))
    assert loose.stop_reason == "answer" and loose.answer == "It is probably fine."


def test_iteration_cap_stops_a_model_that_never_answers():
    forever = [ProviderResponse(tool_calls=(call(str(i), "get_race_state", race_id="R", lap=10),))
               for i in range(10)]
    tools = FakeTools()
    _, _, done = run(ScriptedProvider(forever), AgentConfig(max_iterations=3), tools)
    assert done.stop_reason == "iteration_cap" and done.iterations == 3
    assert len(tools.calls) == 3 and "iteration limit" in done.answer


def test_unknown_tool_and_failed_calls_are_data_the_model_can_see():
    provider = ScriptedProvider([
        ProviderResponse(tool_calls=(call("1", "launch_rocket"),)),
        ProviderResponse(content="I cannot answer that."),
    ])
    _, events, done = run(provider)
    failed = next(e for e in events if isinstance(e, ToolResultEvent))
    assert not failed.ok and "unknown tool" in (failed.error or "")
    tool_msg = provider.calls[1][-1]
    assert tool_msg.role == "tool" and tool_msg.name == "launch_rocket"
    assert done.stop_reason == "abstained"  # nothing supported the answer


def test_ablation_flags_switch_guardrails_off():
    scripted = [
        ProviderResponse(tool_calls=(call("1", "get_race_state", race_id="R", lap=10),)),
        ProviderResponse(content="ALP is 9.9 s behind [rule:2099:D9.9]."),
    ]
    _, _, off = run(ScriptedProvider(list(scripted)),
                    AgentConfig(number_check=False, citation_check=False))
    assert off.stop_reason == "answer" and off.answer.startswith("ALP is 9.9")


def test_a_recorded_run_replays_identically_without_model_or_tools():
    provider = ScriptedProvider([
        ProviderResponse(tool_calls=(call("1", "get_race_state", race_id="R", lap=10),)),
        ProviderResponse(content="ALP is 1.153 s behind."),
    ])
    agent, events, done = run(provider)
    trace = agent.last_trace
    replayed = CopilotAgent(ReplayProvider(trace), ReplayTools(trace, FakeTools().specs()))
    again = list(replayed.stream("What is the gap?", CTX))
    assert again[-1].answer == done.answer
    assert [type(e) for e in again] == [type(e) for e in events]


def test_trace_latency_uses_the_injected_clock():
    ticks = iter(range(100))
    provider = ScriptedProvider([ProviderResponse(content="x")])
    agent = CopilotAgent(provider, FakeTools(), AgentConfig(require_evidence=False),
                         clock=lambda: float(next(ticks)))
    list(agent.stream("q", CTX))
    assert agent.last_trace.steps[0].latency_s == pytest.approx(1.0)



class NoTools(FakeTools):
    def specs(self) -> list[ToolSpec]:
        return []


class SystemSpy:
    name, is_mock = "spy", True

    def __init__(self) -> None:
        self.systems: list[str] = []

    def complete(self, messages, tools):
        self.systems.append(messages[0].content)
        return ProviderResponse(content="ANSWER: 1")


def test_a_configuration_with_no_tools_is_told_it_has_none_and_the_others_are_not():
    from vista.copilot.agent import SYSTEM_PROMPT, SYSTEM_PROMPT_NO_TOOLS

    assert "no tools" in SYSTEM_PROMPT_NO_TOOLS and "Use the tools" not in SYSTEM_PROMPT_NO_TOOLS
    spy = SystemSpy()
    plain = AgentConfig(require_evidence=False, number_check=False, citation_check=False)
    list(CopilotAgent(spy, NoTools(), plain).stream("q", CTX))
    list(CopilotAgent(spy, FakeTools(), plain).stream("q", CTX))
    assert spy.systems == [SYSTEM_PROMPT_NO_TOOLS, SYSTEM_PROMPT]

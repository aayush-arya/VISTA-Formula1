"""The rule-based mock end to end over the committed SYNTHETIC demo bundle. No network."""
import json
from pathlib import Path

import pandas as pd
import pytest

from vista.copilot.agent import AgentConfig, ChatContext, CitationEvent, CopilotAgent, DoneEvent
from vista.copilot.mock import RuleBasedMockProvider
from vista.copilot.rules import RuleIndex, load_chunks_json
from vista.copilot.tools import ToolContext, build_registry
from vista.models.degradation import fit_degradation

BUNDLE = Path(__file__).resolve().parents[1] / "demo_bundle"
RACE = "2099_Demo_Grand_Prix"


def _laps(race_id: str) -> pd.DataFrame:
    if race_id != RACE:
        raise LookupError(race_id)
    df = pd.DataFrame(json.loads((BUNDLE / "laps" / f"{RACE}.json").read_text(encoding="utf-8")))
    df["RaceId"] = RACE
    return df


@pytest.fixture(scope="module")
def tools():
    return build_registry(ToolContext(
        laps_for=_laps, degradation=fit_degradation(_laps(RACE)),
        rules=RuleIndex(load_chunks_json(BUNDLE / "rules" / "demo_rules.json")),
    ))


def ask(tools, question: str, driver: str | None = "BRV", lap: int = 10):
    agent = CopilotAgent(RuleBasedMockProvider(), tools)
    events = list(agent.stream(question, ChatContext(RACE, lap, driver)))
    return agent, events, events[-1]


def test_gap_question_is_answered_from_tool_numbers_and_passes_the_guardrails(tools):
    _, _, done = ask(tools, "How far behind the car ahead is my driver?")
    assert isinstance(done, DoneEvent) and done.stop_reason == "answer"
    assert "BRV is in position" in done.answer and "s behind the car ahead" in done.answer
    assert done.is_mock and done.provider == "mock-rule-based"


def test_tyre_question_adds_the_prediction_with_its_caveat(tools):
    agent, _, done = ask(tools, "How is the tyre pace looking?")
    assert done.stop_reason == "answer" and "not a validated degradation rate" in done.answer
    assert [s.name for s in agent.last_trace.steps if s.kind == "tool"] == [
        "get_race_state", "predict_degradation"]


def test_rules_question_cites_only_the_top_retrieved_chunk(tools):
    _, events, done = ask(tools, "Can cars overtake behind the safety car?")
    assert done.stop_reason == "answer"
    assert "[rule:2099:D5.2]" in done.answer and done.answer.count("[rule:") == 1
    cites = [e for e in events if isinstance(e, CitationEvent)]
    assert [c.id for c in cites] == ["2099:D5.2"] and all(c.synthetic for c in cites)


def test_bad_context_abstains_and_explains_why_instead_of_inventing(tools):
    _, _, done = ask(tools, "Where is everyone?", lap=999)
    assert done.stop_reason == "abstained"
    assert "get_race_state: no laps recorded for lap 999" in done.answer


def test_without_the_prediction_tool_the_mock_cannot_use_it(tools):
    ctx = ToolContext(laps_for=_laps)
    only_state = build_registry(ctx, rules=False, predictions=False)
    agent = CopilotAgent(RuleBasedMockProvider(), only_state, AgentConfig())
    done = list(agent.stream("How is the tyre pace?", ChatContext(RACE, 10, "BRV")))[-1]
    assert [s.name for s in agent.last_trace.steps if s.kind == "tool"] == ["get_race_state"]
    assert "not a validated" not in done.answer


def test_prediction_is_planned_without_the_state_tool_and_understands_next_lap():
    ctx = ToolContext(laps_for=_laps, degradation=fit_degradation(_laps(RACE)))
    predict_only = build_registry(ctx, rules=False, state=False)
    agent = CopilotAgent(RuleBasedMockProvider(), predict_only, AgentConfig())
    done = list(agent.stream(
        "What is the predicted degradation for the next lap?", ChatContext(RACE, 10, "BRV")))[-1]
    calls = [s for s in agent.last_trace.steps if s.kind == "tool"]
    assert [c.name for c in calls] == ["predict_degradation"]
    assert calls[0].arguments["laps_ahead"] == 1
    assert done.stop_reason == "answer"

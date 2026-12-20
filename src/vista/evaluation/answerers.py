"""Systems under test. Each turns a question into an `AnswerRecord` the scorer can read.

- AgentAnswerer: the copilot agent over a tool subset with any provider (a real model or a mock).
- PolicyAnswerer: config E, a fixed rule-based policy over the same tools, no language model.
  It is handed the question's structured kind, which a language model must infer from the text:
  that is what makes it a policy baseline, and the comparison should be read with that in mind.
- PriorAnswerer: a reference with no information about the race, answering with the typical value
  from the other development races. It is the floor for "what you get without grounding"; it is
  not a language model and is labelled as such.
"""
from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, Protocol

import pandas as pd

from vista.copilot.agent import (
    AgentConfig,
    ChatContext,
    CopilotAgent,
    DoneEvent,
    ToolCallEvent,
    ToolResultEvent,
)
from vista.copilot.provider import LLMProvider
from vista.copilot.tools import Tools
from vista.data.pit_events import undercut_attempts
from vista.data.race_state import compute_state
from vista.evaluation.questions import EvalQuestion
from vista.models.tyre_baseline import add_features, clean_laps


@dataclass
class AnswerRecord:
    text: str
    stop_reason: str  # answer | abstained | iteration_cap | no_answer
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_data: list[dict[str, Any]] = field(default_factory=list)  # data of successful calls
    provider: str = ""
    is_mock: bool = False
    iterations: int = 0
    latency_s: float = 0.0
    prompt: str = ""


class Answerer(Protocol):
    def answer(self, q: EvalQuestion) -> AnswerRecord: ...


ToolsFor = Callable[[str], Tools]  # race id -> the tools for questions about that race


def prompt_for(q: EvalQuestion) -> str:
    return ChatContext(q.race_id, q.lap, q.driver).render(q.text)


class AgentAnswerer:
    def __init__(self, provider: LLMProvider, tools_for: ToolsFor, config: AgentConfig) -> None:
        self.provider, self.tools_for, self.config = provider, tools_for, config

    def answer(self, q: EvalQuestion) -> AnswerRecord:
        agent = CopilotAgent(self.provider, self.tools_for(q.race_id), self.config)
        rec = AnswerRecord("", "no_answer", provider=self.provider.name, is_mock=self.provider.is_mock,
                           prompt=prompt_for(q))
        t0 = time.perf_counter()
        for ev in agent.stream(q.text, ChatContext(q.race_id, q.lap, q.driver)):
            if isinstance(ev, ToolCallEvent):
                rec.tool_calls.append({"name": ev.name, "arguments": ev.arguments, "ok": None})
            elif isinstance(ev, ToolResultEvent):
                rec.tool_calls[-1].update(ok=ev.ok, latency_s=round(ev.latency_s, 6), error=ev.error)
                if ev.ok:
                    rec.tool_data.append(ev.data)
            elif isinstance(ev, DoneEvent):
                rec.text, rec.stop_reason, rec.iterations = ev.answer, ev.stop_reason, ev.iterations
        rec.latency_s = round(time.perf_counter() - t0, 6)
        return rec


class PolicyAnswerer:
    """Config E. Calls the tool its question kind needs and formats the result."""

    name = "rule-based-policy"

    def __init__(self, tools_for: ToolsFor) -> None:
        self.tools_for = tools_for

    def answer(self, q: EvalQuestion) -> AnswerRecord:
        tools = self.tools_for(q.race_id)
        rec = AnswerRecord("", "no_answer", provider=self.name, is_mock=True, iterations=0,
                           prompt=prompt_for(q))
        t0 = time.perf_counter()
        if q.kind == "rule":
            name, args = "search_rules", {"query": q.text, "k": 1}
        elif q.kind == "degradation":
            name, args = "predict_degradation", {
                "race_id": q.race_id, "driver": q.driver, "lap": q.lap, "laps_ahead": 1}
        elif q.kind == "undercut":
            name, args = "predict_undercut", {"race_id": q.race_id, "driver": q.driver, "lap": q.lap}
        else:
            name, args = "get_race_state", {"race_id": q.race_id, "lap": q.lap}
            if q.driver:
                args["driver"] = q.driver
        result = tools.call(name, args)
        rec.tool_calls.append({"name": name, "arguments": args, "ok": result.ok, "error": result.error})
        rec.latency_s = round(time.perf_counter() - t0, 6)
        if not result.ok:
            rec.text = f"The {name} tool returned an error: {result.error}."
            return rec
        rec.tool_data.append(result.data)
        rec.text, rec.stop_reason = self._format(q, result.data), "answer"
        return rec

    @staticmethod
    def _format(q: EvalQuestion, data: dict[str, Any]) -> str:
        if q.kind == "rule":
            chunks = data["chunks"]
            if not chunks:
                return "No matching regulation text was found."
            c = chunks[0]
            return f"{c['title']}: {c['text']} [rule:{c['id']}]"
        if q.kind == "degradation":
            v = data["predicted_delta_s"]
            return f"Predicted lap time delta: {v} s.\nANSWER: {v}"
        if q.kind == "undercut":
            pct = data["chance_comes_out_ahead_percent"]
            yes = "YES" if data["more_likely_outcome"] == "ahead" else "NO"
            return f"Chance of coming out ahead: {pct} percent.\nANSWER: {yes}"
        if q.kind == "flag":
            return f"The track status is {data['flag']}.\nANSWER: {data['flag']}"
        focus = data["focus"]
        field_name, value = {
            "position": ("position", focus["position"]), "gap_ahead": ("gap", focus["gap_to_ahead_s"]),
            "tyre_age": ("tyre age", focus["tyre_life"]), "compound": ("compound", focus["compound"]),
        }[q.kind]
        unit = " s" if q.kind == "gap_ahead" else ""
        return f"{q.driver} {field_name}: {value}{unit}.\nANSWER: {value}"


class PriorAnswerer:
    """Reference with no race information: the typical value from the OTHER development races."""

    name = "prior-only-reference"

    def __init__(self, laps_by_race: dict[str, pd.DataFrame], dev_races: list[str]) -> None:
        self.laps_by_race, self.dev_races = laps_by_race, dev_races
        self._cache: dict[str, dict[str, Any]] = {}

    def _priors(self, race_id: str) -> dict[str, Any] | None:
        """Typical values from the other development races, or None if there are none."""
        if race_id in self._cache:
            return self._cache[race_id]
        if not [r for r in self.dev_races if r != race_id]:
            return None
        positions, gaps, ages, compounds, flags, deltas = [], [], [], [], [], []
        for r in self.dev_races:
            if r == race_id:
                continue
            laps = self.laps_by_race[r]
            last = int(laps["LapNumber"].max())
            for lap in range(2, last, max((last - 2) // 8, 1)):
                st = compute_state(laps, lap)
                flags.append(st.flag)
                for d in st.drivers:
                    positions.append(d.position)
                    if d.gap_to_ahead_s is not None:
                        gaps.append(d.gap_to_ahead_s)
                    if d.tyre_life is not None:
                        ages.append(d.tyre_life)
                    if d.compound:
                        compounds.append(d.compound)
            tmp = laps.copy()
            tmp["RaceId"] = r
            deltas += add_features(clean_laps(tmp))["DeltaS"].tolist()
        s = pd.Series
        out = {
            "position": int(s(positions).median()), "gap_ahead": round(float(s(gaps).median()), 3),
            "tyre_age": int(s(ages).median()), "compound": str(s(compounds).mode().iloc[0]),
            "flag": str(s(flags).mode().iloc[0]), "degradation": round(float(s(deltas).median()), 3),
        }
        self._cache[race_id] = out
        return out

    def _undercut_prior(self, race_id: str) -> str | None:
        """The more common outcome among the other development races' undercut attempts."""
        wins = [
            bool(x) for r in self.dev_races if r != race_id
            for x in undercut_attempts(self.laps_by_race[r], r)[0]["success"]
        ]
        return ("YES" if sum(wins) * 2 >= len(wins) else "NO") if wins else None

    def answer(self, q: EvalQuestion) -> AnswerRecord:
        rec = AnswerRecord("", "no_answer", provider=self.name, is_mock=True, prompt=prompt_for(q))
        if q.kind == "rule":
            rec.text = "I do not know the regulations."
            return rec
        if q.kind == "undercut":
            v = self._undercut_prior(q.race_id)
            if v is None:
                rec.text = "No other race has anything to take a typical value from."
                return rec
            rec.text, rec.stop_reason = f"Typically {v}.\nANSWER: {v}", "answer"
            return rec
        priors = self._priors(q.race_id)
        if priors is None:
            rec.text = "No other races are available to take typical values from."
            return rec
        v = priors[q.kind]
        rec.text, rec.stop_reason = f"Typically {v}.\nANSWER: {v}", "answer"
        return rec

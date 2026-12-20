"""A deterministic, rule-based stand-in for an LLM, used by the demo UI and integration tests.

It is NOT a language model. It picks tools from keywords in the question and writes its answer
by filling templates from the tool results, using the numbers exactly as the tools returned them.
Everything that surfaces it carries `is_mock = True`, so a demo can never be mistaken for a result
from a real model.
"""
from __future__ import annotations

import json
import re
from collections.abc import Sequence
from typing import Any

from vista.copilot.types import Message, ProviderResponse, ToolCall, ToolSpec

CONTEXT = re.compile(r"race_id=(\S+) lap=(\d+) driver=(\S+)")
QUESTION = re.compile(r"^Question: (.*)$", re.MULTILINE)
NEXT_LAP = re.compile(r"\bnext lap\b")
TYRE_WORDS = ("tyre", "tire", "degrad", "pace", "stint", "compound", "wear")
UNDERCUT = re.compile(r"\bpits?\b.*\bahead of\b|\bundercut\b")


def driver_ok(ctx: re.Match[str]) -> bool:
    return ctx.group(3) != "none"


SAFETY_CAR_RISK_WORDS = ("chance", "likel", "probab", "risk", "odds", "will there be")
RULE_WORDS = (
    "rule", "regulation", "allowed", "article", "penalty", "overtake", "safety car",
    "safety vehicle", "pit lane", "flag", "must", "may ",
)


class RuleBasedMockProvider:
    name = "mock-rule-based"
    is_mock = True

    def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ProviderResponse:
        user = next((m.content for m in messages if m.role == "user"), "")
        tool_msgs = [m for m in messages if m.role == "tool"]
        if tool_msgs:
            return ProviderResponse(content=self._answer(tool_msgs))
        return ProviderResponse(tool_calls=self._plan(user, {t.name for t in tools}))

    def _plan(self, user: str, available: set[str]) -> tuple[ToolCall, ...]:
        ctx = CONTEXT.search(user)
        q = QUESTION.search(user)
        question = (q.group(1) if q else user).strip()
        low = question.lower()
        calls: list[ToolCall] = []
        if ctx:
            race, lap, driver = ctx.group(1), int(ctx.group(2)), ctx.group(3)
            if "get_race_state" in available:
                args: dict[str, Any] = {"race_id": race, "lap": lap}
                if driver != "none":
                    args["driver"] = driver
                calls.append(ToolCall("call-1", "get_race_state", args))
            if driver != "none" and "predict_degradation" in available and any(
                w in low for w in TYRE_WORDS
            ):
                pargs: dict[str, Any] = {"race_id": race, "driver": driver, "lap": lap}
                if NEXT_LAP.search(low):
                    pargs["laps_ahead"] = 1
                calls.append(ToolCall("call-2", "predict_degradation", pargs))
        if ctx and driver_ok(ctx) and "predict_undercut" in available and UNDERCUT.search(low):
            calls.append(ToolCall("call-5", "predict_undercut", {
                "race_id": ctx.group(1), "driver": ctx.group(3), "lap": int(ctx.group(2))}))
        asks_chance = "safety car" in low and any(w in low for w in SAFETY_CAR_RISK_WORDS)
        if ctx and asks_chance and "predict_safety_car" in available:
            calls.append(
                ToolCall("call-4", "predict_safety_car", {"race_id": ctx.group(1), "lap": int(ctx.group(2))})
            )
        elif "search_rules" in available and any(w in low for w in RULE_WORDS):
            calls.append(ToolCall("call-3", "search_rules", {"query": question}))
        return tuple(calls)

    def _answer(self, tool_msgs: Sequence[Message]) -> str:
        parts: list[str] = []
        for m in tool_msgs:
            payload = json.loads(m.content)
            if not payload["ok"]:
                parts.append(f"The {m.name} tool returned an error: {payload['error']}.")
                continue
            data = payload["data"]
            if m.name == "get_race_state":
                parts.append(self._state(data))
            elif m.name == "predict_degradation":
                parts.append(
                    f"For {data['driver']} on {data['compound']} tyres aged "
                    f"{data['tyre_life_at_prediction']} laps, the development baseline predicts a "
                    f"lap time {data['predicted_delta_s']} s versus the reference pace. "
                    "This is a baseline, not a validated degradation rate."
                )
            elif m.name == "predict_undercut":
                yes = "YES" if data["more_likely_outcome"] == "ahead" else "NO"
                parts.append(
                    f"The development model puts the chance that {data['driver']} comes out ahead "
                    f"of {data['car_ahead']} at {data['chance_comes_out_ahead_percent']} percent. "
                    "It is a rough prior, not a forecast.\nANSWER: " + yes
                )
            elif m.name == "predict_safety_car":
                parts.append(self._safety_car(data))
            elif m.name == "search_rules":
                chunks = data["chunks"]
                if not chunks:
                    parts.append("No matching regulation text was found.")
                for c in chunks[:1]:  # cite only the top-ranked clause; k>1 may include weak matches
                    parts.append(f"Per {c['title']}: {c['text']} [rule:{c['id']}]")
        return " ".join(parts) or "I do not have a tool that can answer that."

    @staticmethod
    def _safety_car(data: dict[str, Any]) -> str:
        if data["safety_car_running"]:
            return (
                f"After lap {data['lap']} a safety car or red flag is already running, so a new "
                "one cannot start. The model does not say how long it will last."
            )
        return (
            f"After lap {data['lap']} the development model puts the chance of a safety car "
            f"starting on the next lap at {data['chance_next_lap_percent']} percent, and of at "
            f"least one within the next {data['laps_ahead']} laps at "
            f"{data['chance_within_laps_ahead_percent']} percent. It is a rough prior fitted on "
            f"{data['safety_car_starts_seen']} safety cars, not a forecast."
        )

    @staticmethod
    def _state(data: dict[str, Any]) -> str:
        text = f"After lap {data['lap']} the flag is {data['flag']}."
        focus = data.get("focus")
        if focus:
            gap = focus["gap_to_ahead_s"]
            ahead = "and leads" if gap is None else f"{gap} s behind the car ahead"
            text += (
                f" {focus['driver']} is in position {focus['position']} on {focus['compound']} "
                f"tyres aged {focus['tyre_life']} laps, {ahead}."
            )
        else:
            order = data["drivers"]
            if order:
                text += f" {order[0]['driver']} leads."
        return text

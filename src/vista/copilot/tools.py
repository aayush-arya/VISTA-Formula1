"""Typed tools the copilot may call. Inputs are validated; failures come back as data.

Every number a tool returns is rounded here, once, so the number guardrail can compare an answer
against exactly what the model was shown.
"""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Protocol

import pandas as pd
from pydantic import BaseModel, Field, ValidationError

from vista.copilot.rules import RuleIndex
from vista.copilot.types import ToolResult, ToolSpec
from vista.data.pit_events import GAP_MAX_S, RESPONSE_MAX_LAPS
from vista.data.race_state import compute_state
from vista.data.track_events import lap_flags
from vista.models.degradation import FittedDegradation
from vista.models.safety_car import SafetyCarHazard
from vista.models.undercut import UndercutModel


class Tools(Protocol):
    def specs(self) -> list[ToolSpec]: ...
    def call(self, name: str, arguments: dict[str, Any]) -> ToolResult: ...


class ToolError(Exception):
    """An expected failure (unknown race, no model loaded). Reported to the model as data.

    `kind` lets other callers (the HTTP API) pick a status code: "not_found" (unknown race, driver
    or lap), "unavailable" (a needed model or corpus is not loaded) or "invalid" (anything else).
    """

    def __init__(self, message: str, kind: str = "invalid") -> None:
        super().__init__(message)
        self.kind = kind


@dataclass
class ToolContext:
    laps_for: Callable[[str], pd.DataFrame]  # raises LookupError for an unknown race
    degradation: FittedDegradation | None = None
    safety_car: SafetyCarHazard | None = None
    undercut: UndercutModel | None = None
    rules: RuleIndex | None = None
    is_demo: bool = True


class GetRaceStateInput(BaseModel):
    race_id: str = Field(description="Race identifier, for example 2023_Italian_Grand_Prix")
    lap: int = Field(ge=1, description="Lap number; the state is after this lap is completed")
    driver: str | None = Field(default=None, description="Optional driver code to focus on")


class PredictDegradationInput(BaseModel):
    race_id: str
    driver: str = Field(description="Driver code")
    lap: int = Field(ge=1, description="Lap at which the driver's current tyre is read")
    laps_ahead: int = Field(default=0, ge=0, le=20, description="Predict this many laps later")


class PredictSafetyCarInput(BaseModel):
    race_id: str
    lap: int = Field(ge=1, description="Lap just completed; the chance is for the laps after it")
    laps_ahead: int = Field(
        default=10, ge=1, le=20, description="Window, in laps, for the chance of at least one"
    )


class PredictUndercutInput(BaseModel):
    race_id: str
    driver: str = Field(description="Driver code of the car that would come into the pits")
    lap: int = Field(ge=2, description="Lap just completed; the car would pit on the next lap")


class SearchRulesInput(BaseModel):
    query: str = Field(min_length=2, description="What to look up in the regulations")
    season: int | None = Field(default=None, description="Restrict to one season")
    k: int = Field(default=3, ge=1, le=8)


def _r(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(float(value), digits)


def _laps(ctx: ToolContext, race_id: str) -> pd.DataFrame:
    try:
        return ctx.laps_for(race_id)
    except LookupError as exc:
        raise ToolError(f"unknown race {race_id!r}", "not_found") from exc


def _get_race_state(ctx: ToolContext, args: GetRaceStateInput) -> dict[str, Any]:
    laps = _laps(ctx, args.race_id)
    try:
        state = compute_state(laps, args.lap)
    except ValueError as exc:
        raise ToolError(str(exc), "not_found") from exc
    drivers = [
        {
            "position": d.position, "driver": d.driver,
            "gap_to_leader_s": _r(d.gap_to_leader_s), "gap_to_ahead_s": _r(d.gap_to_ahead_s),
            "last_lap_s": _r(d.last_lap_s), "compound": d.compound, "tyre_life": d.tyre_life,
            "pit_stops": d.pit_stops, "estimated": d.estimated,
        }
        for d in state.drivers
    ]
    out: dict[str, Any] = {
        "race_id": args.race_id, "lap": state.lap, "flag": state.flag,
        "is_demo": ctx.is_demo, "drivers": drivers,
    }
    if args.driver is not None:
        focus = next((d for d in drivers if d["driver"] == args.driver), None)
        if focus is None:
            raise ToolError(f"driver {args.driver!r} is not running at lap {args.lap}", "not_found")
        out["focus"] = focus
    return out


def _predict_degradation(ctx: ToolContext, args: PredictDegradationInput) -> dict[str, Any]:
    if ctx.degradation is None:
        raise ToolError("no degradation model is loaded", "unavailable")
    laps = _laps(ctx, args.race_id)
    try:
        state = compute_state(laps, args.lap)
    except ValueError as exc:
        raise ToolError(str(exc), "not_found") from exc
    row = next((d for d in state.drivers if d.driver == args.driver), None)
    if row is None:
        raise ToolError(f"driver {args.driver!r} is not running at lap {args.lap}", "not_found")
    if row.compound is None or row.tyre_life is None:
        raise ToolError("tyre compound or age is unknown for this driver at this lap")
    total = int(laps["LapNumber"].max())
    target_lap = args.lap + args.laps_ahead
    delta = ctx.degradation.predict_delta_s(
        tyre_life=row.tyre_life + args.laps_ahead,
        race_progress=min(target_lap, total) / total,
        compound=row.compound,
    )
    return {
        "race_id": args.race_id, "driver": args.driver, "lap": args.lap,
        "laps_ahead": args.laps_ahead, "compound": row.compound,
        "tyre_life_at_prediction": row.tyre_life + args.laps_ahead,
        "predicted_delta_s": _r(delta),
        "meaning": "predicted lap time minus the race's reference pace, in seconds",
        "model": "development baseline, linear regression",
        "trained_on": ctx.degradation.trained_on,
        "n_training_laps": ctx.degradation.n_training_laps,
        "is_demo": ctx.is_demo,
        "caveat": "Development baseline, not a validated tyre degradation rate.",
    }


def _predict_safety_car(ctx: ToolContext, args: PredictSafetyCarInput) -> dict[str, Any]:
    model = ctx.safety_car
    if model is None or not model.is_usable:
        raise ToolError(
            "no safety-car model is loaded (it needs real race data with enough safety cars)",
            "unavailable",
        )
    laps = _laps(ctx, args.race_id)
    total = int(laps["LapNumber"].max())
    if args.lap >= total:
        raise ToolError(f"lap {args.lap} is the last lap of a {total}-lap race", "invalid")
    # Only what had happened by the end of this lap: the race length is known in advance.
    flags = lap_flags(laps[laps["LapNumber"] <= args.lap])
    if args.lap not in flags.index:
        raise ToolError(f"no data for lap {args.lap}", "not_found")
    row = flags.loc[args.lap]
    if bool(row["unknown"]):
        raise ToolError(f"the track status of lap {args.lap} is unknown", "unavailable")
    running = bool(row["safety_car"] or row["red_flag"])
    yellow = bool(row["yellow"])
    window = min(args.laps_ahead, total - args.lap)
    out: dict[str, Any] = {
        "race_id": args.race_id, "lap": args.lap, "laps_ahead": window,
        "safety_car_running": running, "yellow_flag_this_lap": yellow,
        "chance_next_lap_percent": None, "chance_within_laps_ahead_percent": None,
        "model": "development hazard model, logistic on race progress and a yellow flag",
        "n_training_races": len(model.trained_on),
        "safety_car_starts_seen": model.n_events,
        "race_in_training_data": args.race_id in model.trained_on,
        "is_demo": ctx.is_demo,
        "caveat": "A rough prior from a handful of safety cars, not a forecast.",
    }
    if running:
        out["note"] = (
            "A safety car or red flag is already running, so a new one cannot start; "
            "this model does not say how long it will last."
        )
        return out
    nxt = args.lap + 1
    out["chance_next_lap_percent"] = _r(100 * model.onset_probability(nxt, nxt / total, yellow), 1)
    out["chance_within_laps_ahead_percent"] = _r(
        100 * model.p_within(window, nxt, total, yellow), 1
    )
    return out


def _predict_undercut(ctx: ToolContext, args: PredictUndercutInput) -> dict[str, Any]:
    model = ctx.undercut
    if model is None or not model.is_usable:
        raise ToolError(
            "no undercut model is loaded (it needs real race data with enough undercut attempts)",
            "unavailable",
        )
    laps = _laps(ctx, args.race_id)
    total = int(laps["LapNumber"].max())
    if args.lap + 3 > total:
        raise ToolError(f"lap {args.lap + 1} is too late in a {total}-lap race for an undercut", "invalid")
    try:
        state = compute_state(laps, args.lap)
    except ValueError as exc:
        raise ToolError(str(exc), "not_found") from exc
    me = next((d for d in state.drivers if d.driver == args.driver), None)
    if me is None:
        raise ToolError(f"driver {args.driver!r} is not running at lap {args.lap}", "not_found")
    if state.flag in ("SC", "VSC", "RED"):
        raise ToolError("a safety car or red flag is out; the undercut model does not cover that", "invalid")
    if me.position == 1 or me.gap_to_ahead_s is None:
        raise ToolError(f"{args.driver} is leading: there is no car ahead to undercut", "invalid")
    rival = next((d for d in state.drivers if d.position == me.position - 1), None)
    if rival is None or me.tyre_life is None or rival.tyre_life is None:
        raise ToolError("the tyre age of one of the two cars is unknown", "unavailable")
    if me.gap_to_ahead_s > GAP_MAX_S:
        raise ToolError(
            f"the car ahead is {_r(me.gap_to_ahead_s, 1)} s away; the model was fitted on gaps up "
            f"to {GAP_MAX_S:g} s", "invalid",
        )
    progress = (args.lap + 1) / total
    p = model.p_success(float(me.gap_to_ahead_s), float(rival.tyre_life - me.tyre_life), progress)
    return {
        "race_id": args.race_id, "driver": args.driver, "lap": args.lap,
        "car_ahead": rival.driver, "gap_to_car_ahead_s": _r(me.gap_to_ahead_s),
        "driver_tyre_age": me.tyre_life, "car_ahead_tyre_age": rival.tyre_life,
        "chance_comes_out_ahead_percent": _r(100 * p, 1),
        "more_likely_outcome": "ahead" if p >= 0.5 else "behind",
        "meaning": (
            f"if {args.driver} pits next lap and the car ahead stays out, then pits within "
            f"{RESPONSE_MAX_LAPS} laps, the chance {args.driver} is in front once both have stopped"
        ),
        "model": "development logistic model on gap, tyre-age difference and race progress",
        "n_training_attempts": model.n_attempts, "n_training_races": len(model.trained_on),
        "race_in_training_data": args.race_id in model.trained_on,
        "is_demo": ctx.is_demo,
        "caveat": (
            "A rough prior from a few dozen undercut attempts, only for cases where the car ahead "
            "does stop soon. Not a forecast."
        ),
    }


def _search_rules(ctx: ToolContext, args: SearchRulesInput) -> dict[str, Any]:
    if ctx.rules is None:
        raise ToolError("no regulations are loaded", "unavailable")
    hits = ctx.rules.search(args.query, season=args.season, k=args.k)
    return {
        "query": args.query,
        "chunks": [
            {"id": h.chunk.id, "season": h.chunk.season, "article": h.chunk.article,
             "title": h.chunk.title, "text": h.chunk.text, "synthetic": h.chunk.synthetic,
             "score": _r(h.score, 4)}
            for h in hits
        ],
    }


@dataclass(frozen=True)
class _Registered:
    spec: ToolSpec
    model: type[BaseModel]
    fn: Callable[[Any], dict[str, Any]]


class ToolRegistry:
    def __init__(self) -> None:
        self._tools: dict[str, _Registered] = {}

    def register(
        self, name: str, description: str, model: type[BaseModel], fn: Callable[[Any], dict[str, Any]]
    ) -> None:
        spec = ToolSpec(name=name, description=description, parameters=model.model_json_schema())
        self._tools[name] = _Registered(spec, model, fn)

    def specs(self) -> list[ToolSpec]:
        return [t.spec for t in self._tools.values()]

    def call(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        tool = self._tools.get(name)
        if tool is None:
            return ToolResult(ok=False, error=f"unknown tool {name!r}")
        try:
            parsed = tool.model.model_validate(arguments)
        except ValidationError as exc:
            msg = "; ".join(f"{'.'.join(map(str, e['loc']))}: {e['msg']}" for e in exc.errors())
            return ToolResult(ok=False, error=f"invalid arguments: {msg}", error_kind="invalid")
        try:
            return ToolResult(ok=True, data=tool.fn(parsed))
        except ToolError as exc:
            return ToolResult(ok=False, error=str(exc), error_kind=exc.kind)


def build_registry(
    ctx: ToolContext, *, rules: bool = True, predictions: bool = True, state: bool = True,
    safety_car: bool = False, undercut: bool = False,
) -> ToolRegistry:
    """The standard tool set. The flags let the ablation configurations switch tools off.

    `safety_car` and `undercut` are off by default on purpose: the evaluation's configurations are defined by the
    tools they list, and their saved answers must stay valid, so a new tool is opt-in.
    """
    reg = ToolRegistry()
    if state:
        reg.register(
            "get_race_state",
            "Positions, gaps, tyres and flag state for every running driver after a given lap.",
            GetRaceStateInput, lambda a: _get_race_state(ctx, a),
        )
    if predictions:
        reg.register(
            "predict_degradation",
            "Predicted lap-time delta in seconds for a driver's current tyre, now or some laps ahead.",
            PredictDegradationInput, lambda a: _predict_degradation(ctx, a),
        )
    if safety_car:
        reg.register(
            "predict_safety_car",
            "Chance that a safety car starts on the next lap and within the next few laps, from a "
            "rough prior fitted on a few races. Not a forecast.",
            PredictSafetyCarInput, lambda a: _predict_safety_car(ctx, a),
        )
    if undercut:
        reg.register(
            "predict_undercut",
            "Chance that a driver who pits on the next lap comes out ahead of the car directly "
            "ahead of them once that car has pitted too. Rough prior; gaps up to 3 s only.",
            PredictUndercutInput, lambda a: _predict_undercut(ctx, a),
        )
    if rules:
        reg.register(
            "search_rules",
            "Search the regulations. Returns chunks with ids that an answer must cite as [rule:ID].",
            SearchRulesInput, lambda a: _search_rules(ctx, a),
        )
    return reg

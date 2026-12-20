"""Evaluation questions with ground truth, generated per race from lap tables.

Every question carries the race it came from, so splits are always by race. Sampling is seeded
per race (seed + a stable hash of the race id), so a race gets the same questions whatever else
is in the run.

Ground truth for the state questions comes from the same race-state code the copilot's state tool
uses. These questions therefore measure whether a system reads and relays state correctly, not
whether the state itself is right. Validating video-derived state against telemetry is Phase 6.
The degradation question is different: its truth is the lap time actually observed on the next
lap, so it measures predictive error.
"""
from __future__ import annotations

import json
import zlib
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import numpy as np
import pandas as pd

from vista.data.race_state import DriverState, RaceStateData, compute_state
from vista.models.tyre_baseline import add_features, clean_laps

Kind = Literal[
    "position", "gap_ahead", "tyre_age", "compound", "flag", "degradation", "undercut", "rule"
]
STATE_KINDS: tuple[Kind, ...] = ("position", "gap_ahead", "tyre_age", "compound", "flag")
LAP_KINDS: tuple[Kind, ...] = (*STATE_KINDS, "degradation")
Truth = float | int | str | tuple[str, ...]

ANSWER_HINT = " Finish with a line 'ANSWER: <value>'."


@dataclass(frozen=True)
class EvalQuestion:
    id: str
    race_id: str
    lap: int
    driver: str | None
    kind: Kind
    text: str
    truth: Truth
    tolerance: float = 0.0
    synthetic: bool = False

    @property
    def scenario(self) -> str:
        """Questions about the same race and lap share state, so they are bootstrapped together."""
        return f"{self.race_id}:{self.lap}"


def _text(kind: Kind, lap: int, driver: str | None) -> str:
    return {
        "position": f"What position is {driver} in after lap {lap}?",
        "gap_ahead": f"How many seconds behind the car ahead is {driver} after lap {lap}?",
        "tyre_age": f"How many laps old are {driver}'s tyres after lap {lap}?",
        "compound": f"Which tyre compound is {driver} on after lap {lap}?",
        "flag": f"What is the track status after lap {lap}?",
        "degradation": (
            f"After lap {lap}, what lap-time delta in seconds versus the race reference pace "
            f"does the degradation model predict for {driver}'s next lap?"
        ),
        "undercut": (
            f"After lap {lap}, {driver} is running directly behind another car and comes into the "
            "pits on the next lap. The car ahead stays out and pits within the next 8 laps. Once "
            f"both cars have pitted, will {driver} be ahead of that car? Answer YES or NO."
        ),
    }[kind] + ANSWER_HINT


def race_rng(seed: int, race_id: str) -> np.random.Generator:
    return np.random.default_rng([seed, zlib.crc32(race_id.encode("utf-8"))])


def _qid(race_id: str, kind: str, lap: int, driver: str | None) -> str:
    return f"{race_id}|{kind}|{lap}|{driver or '-'}"


def generate_questions(
    laps: pd.DataFrame, *, seed: int, per_kind: int = 12, gap_tol_s: float = 0.01,
    degradation_tol_s: float = 1.0, synthetic: bool = False,
    kinds: Sequence[Kind] = LAP_KINDS,
) -> list[EvalQuestion]:
    """Questions for ONE race. `laps` is that race's lap table with a RaceId column."""
    race_id = str(laps["RaceId"].iloc[0])
    rng = race_rng(seed, race_id)
    last = int(laps["LapNumber"].max())
    # Lap 1 is a standing start and the final lap has no "next lap", so sample in between.
    candidates = [lap for lap in range(2, last) if (laps["LapNumber"] == lap).any()]
    states: dict[int, RaceStateData] = {}

    def state(lap: int) -> RaceStateData:
        if lap not in states:
            states[lap] = compute_state(laps, lap)
        return states[lap]

    def pairs(ok: Callable[[DriverState], bool]) -> list[tuple[int, str, DriverState]]:
        out = []
        for lap in candidates:
            for d in state(lap).drivers:
                if not d.estimated and ok(d):
                    out.append((lap, d.driver, d))
        return out

    def pick(items: list, n: int) -> list:
        if not items:
            return []
        idx = rng.permutation(len(items))[: min(n, len(items))]
        return [items[i] for i in sorted(idx)]

    def make(kind: Kind, lap: int, driver: str | None, truth: Truth, tol: float = 0.0) -> EvalQuestion:
        return EvalQuestion(_qid(race_id, kind, lap, driver), race_id, lap, driver, kind,
                            _text(kind, lap, driver), truth, tol, synthetic)

    qs: list[EvalQuestion] = []
    if "position" in kinds:
        qs += [make("position", lap, drv, d.position) for lap, drv, d in pick(pairs(lambda d: True), per_kind)]
    if "gap_ahead" in kinds:
        qs += [make("gap_ahead", lap, drv, round(float(d.gap_to_ahead_s), 3), gap_tol_s)
               for lap, drv, d in pick(pairs(lambda d: d.gap_to_ahead_s is not None), per_kind)]
    if "tyre_age" in kinds:
        qs += [make("tyre_age", lap, drv, int(d.tyre_life))
               for lap, drv, d in pick(pairs(lambda d: d.tyre_life is not None), per_kind)]
    if "compound" in kinds:
        qs += [make("compound", lap, drv, str(d.compound))
               for lap, drv, d in pick(pairs(lambda d: d.compound is not None), per_kind)]
    if "flag" in kinds:
        flags = {lap: state(lap).flag for lap in candidates}
        known = [lap for lap, f in flags.items() if f != "UNKNOWN"]
        rare = [lap for lap in known if flags[lap] != "GREEN"]
        common = [lap for lap in known if flags[lap] == "GREEN"]
        chosen = sorted(pick(rare, per_kind // 2) + pick(common, per_kind - min(len(rare), per_kind // 2)))
        qs += [make("flag", lap, None, flags[lap]) for lap in chosen]
    if "degradation" in kinds:
        cl = add_features(clean_laps(laps))
        observed = {
            (str(d), int(n)): (str(c), int(t), float(delta))
            for d, n, c, t, delta in zip(
                cl["Driver"], cl["LapNumber"], cl["Compound"], cl["TyreLife"], cl["DeltaS"],
                strict=True,
            )
        }
        eligible = []
        for lap, drv, d in pairs(lambda d: d.tyre_life is not None and d.compound is not None):
            nxt = observed.get((drv, lap + 1))
            # Same stint only: same compound and one lap older, so the tool's "laps ahead" applies.
            if nxt and d.tyre_life is not None and nxt[0] == d.compound and nxt[1] == d.tyre_life + 1:
                eligible.append((lap, drv, round(nxt[2], 3)))
        qs += [make("degradation", lap, drv, truth, degradation_tol_s) for lap, drv, truth in pick(eligible, per_kind)]
    return qs


def undercut_questions(
    laps: pd.DataFrame, *, seed: int, per_race: int = 8, synthetic: bool = False
) -> list[EvalQuestion]:
    """One yes/no question per undercut attempt in a race (at most `per_race`, sampled by seed).

    The truth is what happened in the race, read from the lap table after both cars had pitted,
    so it does not come from any tool a system is given. The question carries only what is known
    at the decision: the race, the lap and the driver.
    """
    from vista.data.pit_events import undercut_attempts

    race_id = str(laps["RaceId"].iloc[0])
    attempts, _ = undercut_attempts(laps, race_id)
    if attempts.empty:
        return []
    rng = np.random.default_rng([seed, zlib.crc32(race_id.encode("utf-8")), 7])
    take = sorted(rng.permutation(len(attempts))[: min(per_race, len(attempts))])
    out = []
    for i in take:
        a = attempts.iloc[int(i)]
        lap, driver = int(a["decision_lap"]) - 1, str(a["driver"])
        out.append(EvalQuestion(
            _qid(race_id, "undercut", lap, driver), race_id, lap, driver, "undercut",
            _text("undercut", lap, driver), "YES" if bool(a["success"]) else "NO", 0.0, synthetic,
        ))
    return out


@dataclass(frozen=True)
class RuleQuestionSet:
    questions: list[EvalQuestion]


def load_rule_questions(path: Path, *, race_id: str, lap: int = 2) -> list[EvalQuestion]:
    """Rule questions from a JSON file: [{id, question, expected_ids, synthetic?}].

    They are attached to a race and lap only because the copilot's prompt carries a context.
    """
    items = json.loads(path.read_text(encoding="utf-8"))
    out = []
    for it in items:
        out.append(EvalQuestion(
            id=f"rule|{it['id']}", race_id=race_id, lap=lap, driver=None, kind="rule",
            text=str(it["question"]), truth=tuple(it["expected_ids"]),
            synthetic=bool(it.get("synthetic", False)),
        ))
    return out

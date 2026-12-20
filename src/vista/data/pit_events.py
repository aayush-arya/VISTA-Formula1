"""Undercut attempts, derived from a race's lap table.

An attempt is one car (A) stopping while the car directly ahead of it (B) stays out, and what
happened to their order once B had stopped too. Everything the predictor may use is read at the end
of the lap BEFORE A's in-lap; the outcome is read later and is never a feature.

Definition (fixed before any outcome was looked at; see docs/model_cards/undercut.md):
- A stop is a lap where `Stint` increases (the out-lap); the in-lap is the lap before it.
- At the end of lap L-1, B is the car immediately ahead of A on cumulative race time, and the gap is
  at most `GAP_MAX_S`.
- B does not stop on laps L-1 to L+1, and does stop within `RESPONSE_MAX_LAPS` laps of L.
- The order is compared on the lap after B's out-lap; A must not stop again before then.
- Any lap of the window with a safety car, virtual safety car or red flag drops the attempt.
- Cars with a missing lap time or stint, cars that did not run 90% of the race, and dry-race
  finishers with a single stint (their stops are missing from the data) are ignored entirely.

Positions come from cumulative lap time at the line, not official timing, so gaps are approximate.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

GAP_MAX_S = 3.0
RESPONSE_MAX_LAPS = 8
MIN_FINISH_FRACTION = 0.9
MIN_DECISION_LAP = 3  # A's in-lap; needs a settled order before it
NEUTRAL = {"4", "5", "6"}  # safety car, red flag, virtual safety car

DTYPES = {
    "race_id": "object", "driver": "object", "rival": "object", "decision_lap": "int64",
    "gap_s": "float64", "a_tyre_age": "float64", "b_tyre_age": "float64", "age_diff": "float64",
    "progress": "float64", "ref_lap": "int64", "success": "bool",
}
COLUMNS = list(DTYPES)
LAP_COLUMNS = ["Driver", "LapNumber", "LapTimeS", "Stint", "TyreLife", "TrackStatus", "Rainfall"]


def _frame(rows: list[dict[str, object]]) -> pd.DataFrame:
    """Attempts with fixed dtypes, also when there are none."""
    return pd.DataFrame(rows, columns=COLUMNS).astype(DTYPES)


@dataclass(frozen=True)
class Exclusions:
    """Why candidate stops were not attempts. Counts, so the loss of data is visible."""

    reasons: dict[str, int]

    def add(self, reason: str) -> None:
        self.reasons[reason] = self.reasons.get(reason, 0) + 1


def _usable_drivers(laps: pd.DataFrame, times: pd.DataFrame, stints: pd.DataFrame,
                    n_laps: int, ex: Exclusions) -> list[str]:
    wet = "Rainfall" in laps and float((laps["Rainfall"].fillna(0) > 0).mean()) > 0.05
    lap_numbers = times.index.to_numpy(dtype=int)
    ok: list[str] = []
    for drv in times.columns:
        t = times[drv].to_numpy(dtype=float)
        st = stints[drv].to_numpy(dtype=float)
        ran = np.isfinite(t) | np.isfinite(st)
        if not ran.any():
            ex.add("driver: no laps")
            continue
        last = int(lap_numbers[ran].max())
        span = lap_numbers <= last
        if not (np.isfinite(t[span]).all() and np.isfinite(st[span]).all()):
            ex.add("driver: missing lap time or stint")
        elif last < MIN_FINISH_FRACTION * n_laps:
            ex.add("driver: ran under 90% of the race")
        elif not wet and len(np.unique(st[span])) < 2:
            ex.add("driver: dry-race finisher with one stint (stops missing)")
        else:
            ok.append(str(drv))
    return ok


def undercut_attempts(laps: pd.DataFrame, race_id: str) -> tuple[pd.DataFrame, Exclusions]:
    """All resolved undercut attempts in one race, plus counts of what was left out."""
    ex = Exclusions({})
    n_laps = int(laps["LapNumber"].max())
    times = laps.pivot(index="LapNumber", columns="Driver", values="LapTimeS").sort_index()
    stints = laps.pivot(index="LapNumber", columns="Driver", values="Stint").sort_index()
    ages = laps.pivot(index="LapNumber", columns="Driver", values="TyreLife").sort_index()
    status = laps.assign(TrackStatus=laps["TrackStatus"].astype(str))
    neutral_laps = set(
        status.loc[status["TrackStatus"].isin(NEUTRAL), "LapNumber"].to_numpy(dtype=int).tolist()
    )
    drivers = _usable_drivers(laps, times, stints, n_laps, ex)
    if len(drivers) < 6:
        return _frame([]), ex

    lap_row = {int(lap): i for i, lap in enumerate(times.index)}
    col = {d: j for j, d in enumerate(drivers)}
    clock = times[drivers].cumsum().to_numpy(dtype=float)  # when each car crossed the line, per lap
    tyre_age = ages[drivers].to_numpy(dtype=float)
    stops: dict[str, list[int]] = {}
    for d in drivers:
        s = stints[d].dropna()  # only laps the car ran: a missing stint is not a stop
        laps_run: list[int] = s.index.to_numpy(dtype=int).tolist()
        v = s.to_numpy(dtype=float)
        stops[d] = [laps_run[i] for i in range(1, len(v)) if v[i] != v[i - 1]]

    def at(grid: np.ndarray, lap: int, driver: str) -> float:
        return float(grid[lap_row[lap], col[driver]])

    rows: list[dict[str, object]] = []
    for a in drivers:
        for out_a in stops[a]:
            lin = out_a - 1
            if lin < MIN_DECISION_LAP or out_a > n_laps - 2:
                ex.add("stop: too early or too late")
                continue
            before = clock[lap_row[lin - 1]]
            known = [(before[col[d]], d) for d in drivers if np.isfinite(before[col[d]])]
            order = [d for _, d in sorted(known)]
            if a not in order:
                ex.add("stop: no timing before it")
                continue
            rank = order.index(a)
            if rank == 0:
                ex.add("stop: A was leading")
                continue
            b = order[rank - 1]
            gap = at(clock, lin - 1, a) - at(clock, lin - 1, b)
            if gap > GAP_MAX_S:
                ex.add("stop: car ahead more than 3 s away")
                continue
            if any(lin - 1 <= o <= lin + 1 for o in stops[b]):
                ex.add("stop: car ahead stopped at the same time")
                continue
            later = [o for o in stops[b] if o > lin + 1]
            if not later or later[0] - lin > RESPONSE_MAX_LAPS:
                ex.add("stop: car ahead did not stop within 8 laps")
                continue
            ref = later[0] + 1
            if ref > n_laps:
                ex.add("stop: outcome lap beyond the race")
                continue
            if any(out_a < o <= ref for o in stops[a]):
                ex.add("stop: A stopped again before the outcome")
                continue
            if any(lap in neutral_laps for lap in range(lin - 1, ref + 1)):
                ex.add("stop: safety car or red flag in the window")
                continue
            a_age, b_age = at(tyre_age, lin - 1, a), at(tyre_age, lin - 1, b)
            if not (np.isfinite(a_age) and np.isfinite(b_age)):
                ex.add("stop: tyre age unknown")
                continue
            rows.append({
                "race_id": race_id, "driver": a, "rival": b, "decision_lap": lin,
                "gap_s": round(gap, 3), "a_tyre_age": a_age, "b_tyre_age": b_age,
                "age_diff": b_age - a_age, "progress": lin / n_laps, "ref_lap": ref,
                "success": bool(at(clock, ref, a) < at(clock, ref, b)),
            })
    return _frame(rows), ex

"""Race state at a given lap, derived from a lap table (positions, gaps, tyres, flag).

Positions are ordered by cumulative race time through the requested lap. Missing lap times are
filled with that driver's median lap time and the driver is marked `estimated`, so the ordering
degrades gracefully but is never presented as exact.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

FLAG_BY_STATUS = {"1": "GREEN", "2": "YELLOW", "4": "SC", "5": "RED", "6": "VSC", "?": "UNKNOWN"}


@dataclass(frozen=True)
class DriverState:
    driver: str
    driver_number: int | None
    position: int
    gap_to_leader_s: float
    gap_to_ahead_s: float | None
    last_lap_s: float | None
    compound: str | None
    tyre_life: int | None
    pit_stops: int | None
    estimated: bool


@dataclass(frozen=True)
class RaceStateData:
    lap: int
    flag: str
    drivers: list[DriverState]


def _opt_int(value: object) -> int | None:
    return None if pd.isna(value) else int(value)  # type: ignore[arg-type]


def _opt_float(value: object) -> float | None:
    return None if pd.isna(value) else float(value)  # type: ignore[arg-type]


def compute_state(laps: pd.DataFrame, lap: int) -> RaceStateData:
    """State after `lap` completed laps. Raises ValueError if `lap` has no data."""
    upto = laps[laps["LapNumber"] <= lap]
    at_lap = laps[laps["LapNumber"] == lap]
    if at_lap.empty:
        raise ValueError(f"no laps recorded for lap {lap}")

    medians = laps.groupby("Driver")["LapTimeS"].median()
    rows = []
    for driver, g in upto.groupby("Driver"):
        # Only drivers who completed this lap are still running at this point.
        current = g[g["LapNumber"] == lap]
        if current.empty:
            continue
        times = g["LapTimeS"]
        estimated = bool(times.isna().any())
        total = float(times.fillna(medians.get(driver, float("nan"))).sum())
        cur = current.iloc[0]
        stint = _opt_int(cur["Stint"]) if "Stint" in current else None
        rows.append({
            "driver": str(driver),
            "driver_number": _opt_int(cur["DriverNumber"]) if "DriverNumber" in current else None,
            "total": total, "last_lap": _opt_float(cur["LapTimeS"]),
            "compound": None if pd.isna(cur["Compound"]) else str(cur["Compound"]),
            "tyre_life": _opt_int(cur["TyreLife"]),
            "pit_stops": None if stint is None else max(stint - 1, 0),
            "estimated": estimated,
        })
    ordered = sorted(rows, key=lambda r: r["total"])
    leader = ordered[0]["total"]
    drivers = []
    for i, r in enumerate(ordered):
        drivers.append(DriverState(
            driver=r["driver"], driver_number=r["driver_number"], position=i + 1,
            gap_to_leader_s=round(r["total"] - leader, 3),
            gap_to_ahead_s=None if i == 0 else round(r["total"] - ordered[i - 1]["total"], 3),
            last_lap_s=r["last_lap"], compound=r["compound"], tyre_life=r["tyre_life"],
            pit_stops=r["pit_stops"], estimated=r["estimated"],
        ))
    status = at_lap["TrackStatus"].astype(str).mode()
    flag = FLAG_BY_STATUS.get(str(status.iloc[0]), "UNKNOWN") if not status.empty else "UNKNOWN"
    return RaceStateData(lap=lap, flag=flag, drivers=drivers)

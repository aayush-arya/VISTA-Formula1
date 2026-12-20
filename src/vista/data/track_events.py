"""Safety-car, virtual-safety-car and red-flag periods, derived from the lap tables.

A lap table gives each driver's lap one TrackStatus code ("1" green, "2" yellow, "6" virtual safety
car, "4" safety car, "5" red, "?" unknown), with the worst status winning inside a lap. Two
consequences are real limits of this data:

* A lap that overlaps both a safety car and a red flag shows only "5", so a safety car that runs
  into a red flag is seen as red from that lap on. `safety_car_events` therefore treats a run of
  safety-car or red-flag laps as one period.
* The codes come from race-control messages matched by a heuristic (see `vista.data.openf1`), not
  from the official track-status feed.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pandas as pd

SAFETY_CAR = "4"
VIRTUAL_SAFETY_CAR = "6"
RED_FLAG = "5"
YELLOW = "2"


def lap_flags(laps: pd.DataFrame) -> pd.DataFrame:
    """One row per race lap number: whether ANY driver's lap carried each status."""
    if laps.empty:
        raise ValueError("no laps")
    status = laps[["LapNumber", "TrackStatus"]].assign(TrackStatus=lambda d: d["TrackStatus"].astype(str))
    grouped = status.groupby("LapNumber")["TrackStatus"]
    out = pd.DataFrame(
        {
            "yellow": grouped.apply(lambda s: bool((s == YELLOW).any())),
            "virtual_safety_car": grouped.apply(lambda s: bool((s == VIRTUAL_SAFETY_CAR).any())),
            "safety_car": grouped.apply(lambda s: bool((s == SAFETY_CAR).any())),
            "red_flag": grouped.apply(lambda s: bool((s == RED_FLAG).any())),
            # Every driver's status this lap is unknown: the lap says nothing either way.
            "unknown": grouped.apply(lambda s: bool((s == "?").all())),
        }
    )
    return out.sort_index()


@dataclass(frozen=True)
class Period:
    first_lap: int
    last_lap: int

    @property
    def laps(self) -> int:
        return self.last_lap - self.first_lap + 1


def _runs(mask: pd.Series) -> list[Period]:
    """Maximal runs of consecutive lap numbers where `mask` is true."""
    laps = [int(n) for n in mask.index[mask.to_numpy()]]
    out: list[Period] = []
    for lap in laps:
        if out and lap == out[-1].last_lap + 1:
            out[-1] = Period(out[-1].first_lap, lap)
        else:
            out.append(Period(lap, lap))
    return out


def safety_car_events(flags: pd.DataFrame) -> list[Period]:
    """Safety-car periods: runs of safety-car or red-flag laps that contain a safety-car lap."""
    neutral = flags["safety_car"] | flags["red_flag"]
    return [p for p in _runs(neutral) if flags.loc[p.first_lap : p.last_lap, "safety_car"].any()]


def virtual_safety_car_events(flags: pd.DataFrame) -> list[Period]:
    return _runs(flags["virtual_safety_car"])


def red_flag_laps(flags: pd.DataFrame) -> int:
    return int(flags["red_flag"].sum())


def summarize(laps_by_race: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """One row per race: laps, how many laps have no usable status, and the event counts.

    `first_sc_lap` is a nullable integer: a race with no safety car has a true missing value.
    """
    columns = ["race_id", "laps", "unknown_laps", "sc_events", "sc_laps", "first_sc_lap",
               "vsc_events", "vsc_laps", "red_flag_laps"]
    rows = []
    for race_id, laps in sorted(laps_by_race.items()):
        flags = lap_flags(laps)
        sc = safety_car_events(flags)
        vsc = virtual_safety_car_events(flags)
        rows.append(
            {
                "race_id": race_id,
                "laps": int(flags.index.max()),
                "unknown_laps": int(flags["unknown"].sum()),
                "sc_events": len(sc),
                "sc_laps": sum(p.laps for p in sc),
                "first_sc_lap": sc[0].first_lap if sc else None,
                "vsc_events": len(vsc),
                "vsc_laps": sum(p.laps for p in vsc),
                "red_flag_laps": red_flag_laps(flags),
            }
        )
    out = pd.DataFrame(rows, columns=columns)
    out["first_sc_lap"] = out["first_sc_lap"].astype("Int64")
    return out


def load_races(
    dirs: list[Path], holdout: str | None,
    columns: tuple[str, ...] = ("Driver", "LapNumber", "TrackStatus"),
) -> dict[str, pd.DataFrame]:
    """Lap tables (by default Driver, LapNumber, TrackStatus) keyed by race id, from several folders.

    The held-out race is always dropped, and the same race in two folders is an error: it would be
    counted twice. There is deliberately no way to ask for the held-out race here.
    """
    races: dict[str, pd.DataFrame] = {}
    for folder in dirs:
        for path in sorted(folder.glob("*.parquet")):
            if path.stem == holdout:
                continue
            if path.stem in races:
                raise ValueError(f"{path.stem} appears in more than one folder")
            races[path.stem] = pd.read_parquet(path, columns=list(columns))
    return races

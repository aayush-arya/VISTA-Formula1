from __future__ import annotations

from typing import Annotated, Any

import pandas as pd
from fastapi import APIRouter, Depends, HTTPException, Query

from vista.data.race_state import DriverState, compute_state
from vista_api.deps import get_repo
from vista_api.repository import NotFoundError, Repository
from vista_api.schemas import DriverStateOut, LapOut, RaceStateOut, RaceSummary

router = APIRouter(prefix="/races", tags=["races"])
Repo = Annotated[Repository, Depends(get_repo)]


def _laps_or_404(repo: Repository, race_id: str) -> pd.DataFrame:
    try:
        return repo.get_laps(race_id)
    except NotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


def _i(value: Any) -> int | None:
    return None if pd.isna(value) else int(value)


def _f(value: Any) -> float | None:
    return None if pd.isna(value) else float(value)


def _s(value: Any) -> str | None:
    return None if pd.isna(value) else str(value)


@router.get("", response_model=list[RaceSummary])
def list_races(repo: Repo) -> list[RaceSummary]:
    return repo.list_races()


@router.get("/{race_id}/laps", response_model=list[LapOut])
def race_laps(race_id: str, repo: Repo, driver: str | None = None) -> list[LapOut]:
    df = _laps_or_404(repo, race_id)
    if driver is not None:
        df = df[df["Driver"] == driver]
        if df.empty:
            raise HTTPException(status_code=404, detail=f"unknown driver {driver!r}")
    records: list[dict[str, Any]] = df.sort_values(["Driver", "LapNumber"]).to_dict("records")  # type: ignore[assignment]
    return [
        LapOut(
            driver=str(r["Driver"]), driver_number=_i(r.get("DriverNumber")), lap=int(r["LapNumber"]),
            lap_time_s=_f(r.get("LapTimeS")), compound=_s(r.get("Compound")),
            tyre_life=_i(r.get("TyreLife")), is_pit_lap=bool(r.get("IsPitLap", False)),
            track_status=_s(r.get("TrackStatus")),
        )
        for r in records
    ]


def _to_out(d: DriverState) -> DriverStateOut:
    return DriverStateOut(**d.__dict__)


@router.get("/{race_id}/state", response_model=RaceStateOut)
def race_state(
    race_id: str, repo: Repo, lap: Annotated[int, Query(ge=1)], driver: str | None = None
) -> RaceStateOut:
    df = _laps_or_404(repo, race_id)
    try:
        state = compute_state(df, lap)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    drivers = [_to_out(d) for d in state.drivers]
    focus = None
    if driver is not None:
        focus = next((d for d in drivers if d.driver == driver), None)
        if focus is None:
            raise HTTPException(status_code=404, detail=f"driver {driver!r} not running at lap {lap}")
    return RaceStateOut(race_id=race_id, lap=lap, flag=state.flag, is_demo=repo.is_demo,
                        drivers=drivers, focus=focus)

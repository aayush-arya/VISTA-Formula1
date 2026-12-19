"""OpenF1 data source (https://openf1.org/docs). Historical data from 2023 needs no login.

Facts taken from the official docs: base URL `https://api.openf1.org/v1`, JSON responses, filters
passed as query parameters. The docs state no rate limit, so this client applies its own
conservative throttle and backs off on HTTP 429/5xx. OpenF1 is an unofficial project; F1 marks
belong to Formula One Licensing B.V.

`laps` has no tyre or track-status columns, so `build_lap_table` derives them:
- Compound/TyreLife from `stints` (tyre_age_at_start + laps since lap_start).
- IsPitLap from `is_pit_out_lap` and the lap numbers in `pit`.
- TrackStatus from `race_control` flag/safety-car events (a heuristic, see `_status_windows`).
"""
from __future__ import annotations

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pandas as pd

from vista.data.http import CachedJsonClient, HttpSourceError
from vista.data.schema import RaceRef

BASE_URL = "https://api.openf1.org/v1"
Rows = list[dict[str, Any]]


class OpenF1Error(HttpSourceError):
    pass


class OpenF1Client(CachedJsonClient):
    """OpenF1 client. The docs state no rate limit, so we use a conservative 1 request/second."""

    def __init__(
        self,
        cache_dir: Path | str = "data/cache/openf1",
        min_interval_s: float = 1.0,
        max_retries: int = 5,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(BASE_URL, cache_dir, min_interval_s, None, max_retries, client, sleep, clock)

    def is_empty_result(self, resp: httpx.Response) -> bool:
        # Observed behaviour (not in the docs): empty results are a 404 with this body.
        return resp.status_code == 404 and _is_no_results(resp)

    def get(self, endpoint: str, **params: Any) -> Rows:
        try:
            return self.get_json(f"/{endpoint}", **params)
        except HttpSourceError as exc:
            raise OpenF1Error(str(exc)) from exc


def _is_no_results(resp: httpx.Response) -> bool:
    try:
        return resp.json().get("detail") == "No results found."
    except (ValueError, AttributeError):
        return False


def _ts(series: pd.Series) -> pd.Series:  # type: ignore[type-arg]
    return pd.to_datetime(series, utc=True, format="ISO8601")


def _none_if_nan(value: Any) -> Any:
    """Missing values arrive as NaN, which is never equal to itself and so breaks dict lookups."""
    return None if pd.isna(value) else value


def _status_windows(race_control: pd.DataFrame) -> list[tuple[pd.Timestamp, pd.Timestamp, str]]:
    """Heuristic non-green windows from race control: (start, end, status code).

    Status codes follow the FastF1 convention: "2" yellow, "4" safety car, "6" virtual safety car,
    "5" red. Yellow/red windows open on the flag and close on the next CLEAR/GREEN for the same
    (scope, sector). Safety-car windows are matched on message text ("DEPLOYED" opens,
    "IN THIS LAP" or "ENDING" closes). This approximates the official track status.

    Two things the real messages forced, both checked against races that had red flags:

    * A missing sector is read back from the API as NaN, and NaN never equals itself, so a
      track-wide red flag (no sector) could not be found again by its "TRACK CLEAR" and stayed open
      to the end of the race. Missing scope and sector are normalised to None before they are used
      as a key.
    * A red flag stops the race and no "SAFETY CAR IN THIS LAP" follows, so a safety car (or virtual
      safety car) that was running ends at the red flag. Otherwise it stayed open to the end of the
      race and hid every later one.

    Still approximate: the field may keep following the safety car for a lap after a restart, which
    is not represented, and a red flag shown after the chequered flag opens a window that is never
    closed (harmless: no laps follow it).
    """
    if race_control.empty:
        return []
    rc = race_control.copy()
    rc["date"] = _ts(rc["date"])
    rc = rc.sort_values("date")
    end_of_data = rc["date"].max()
    open_flag: dict[tuple[Any, Any], tuple[pd.Timestamp, str]] = {}
    open_sc: pd.Timestamp | None = None
    open_vsc: pd.Timestamp | None = None
    windows: list[tuple[pd.Timestamp, pd.Timestamp, str]] = []
    for row in rc.itertuples(index=False):
        flag = str(getattr(row, "flag", "") or "")
        category = str(getattr(row, "category", "") or "")
        message = str(getattr(row, "message", "") or "").upper()
        date: pd.Timestamp = row.date  # type: ignore[assignment]
        key = (_none_if_nan(getattr(row, "scope", None)), _none_if_nan(getattr(row, "sector", None)))
        if category == "SafetyCar":
            if "VIRTUAL" in message:
                if "DEPLOYED" in message and open_vsc is None:
                    open_vsc = date
                elif "ENDING" in message and open_vsc is not None:
                    windows.append((open_vsc, date, "6"))
                    open_vsc = None
            elif "DEPLOYED" in message and open_sc is None:
                if open_vsc is not None:  # virtual safety car escalated to a full safety car
                    windows.append((open_vsc, date, "6"))
                    open_vsc = None
                open_sc = date
            elif open_sc is not None and "IN THIS LAP" in message:
                windows.append((open_sc, date, "4"))
                open_sc = None
        elif flag == "RED":
            if open_sc is not None:
                windows.append((open_sc, date, "4"))
                open_sc = None
            if open_vsc is not None:
                windows.append((open_vsc, date, "6"))
                open_vsc = None
            if key not in open_flag:
                open_flag[key] = (date, "5")
        elif flag in ("YELLOW", "DOUBLE YELLOW") and key not in open_flag:
            open_flag[key] = (date, "2")
        elif flag in ("CLEAR", "GREEN") and key in open_flag:
            start, code = open_flag.pop(key)
            windows.append((start, date, code))
    windows.extend((s, end_of_data, c) for s, c in open_flag.values())
    if open_sc is not None:
        windows.append((open_sc, end_of_data, "4"))
    if open_vsc is not None:
        windows.append((open_vsc, end_of_data, "6"))
    return windows


def _track_status(lap_start: pd.Series, lap_end: pd.Series, windows: list) -> pd.Series:  # type: ignore[type-arg]
    # Worst status wins: red > safety car > virtual safety car > yellow > green.
    severity = {"1": 0, "2": 1, "6": 2, "4": 3, "5": 4}
    status = pd.Series("1", index=lap_start.index, dtype=object)
    for start, end, code in windows:
        hit = (lap_start < end) & (lap_end > start)
        worse = hit & status.map(severity).lt(severity[code])
        status[worse] = code
    # Laps without a start time cannot be placed in any window: mark unknown, never green.
    status[lap_start.isna()] = "?"
    return status


def build_lap_table(
    race: RaceRef,
    laps: Rows,
    stints: Rows,
    pits: Rows,
    race_control: Rows,
    weather: Rows,
    drivers: Rows,
) -> pd.DataFrame:
    """Combine raw OpenF1 tables into the lap table defined in `vista.data.schema`."""
    df = pd.DataFrame(laps)
    if df.empty:
        raise OpenF1Error(f"no laps returned for {race.race_id}")
    df = df.rename(columns={"driver_number": "DriverNumber", "lap_number": "LapNumber"})
    df["LapTimeS"] = pd.to_numeric(df["lap_duration"], errors="coerce")
    df["lap_start"] = _ts(df["date_start"])
    df["lap_end"] = df["lap_start"] + pd.to_timedelta(df["LapTimeS"].fillna(0.0), unit="s")

    # Tyres: join each lap to the stint that contains it.
    st = pd.DataFrame(stints).rename(columns={
        "driver_number": "DriverNumber", "stint_number": "Stint",
        "lap_start": "s_start", "lap_end": "s_end"})
    cand = df[["DriverNumber", "LapNumber"]].merge(
        st[["DriverNumber", "Stint", "s_start", "s_end", "compound", "tyre_age_at_start"]],
        on="DriverNumber")
    cand = cand[(cand["LapNumber"] >= cand["s_start"]) & (cand["LapNumber"] <= cand["s_end"])]
    cand = cand.drop_duplicates(["DriverNumber", "LapNumber"])
    df = df.merge(cand.drop(columns=["s_end"]), on=["DriverNumber", "LapNumber"], how="left")
    df["Compound"] = df["compound"].astype("string").str.upper()
    df["TyreLife"] = (pd.to_numeric(df["tyre_age_at_start"], errors="coerce")
                      + (df["LapNumber"] - pd.to_numeric(df["s_start"], errors="coerce")))

    # Pit laps: out-laps from `laps`, in-laps from `pit`.
    pit_laps = {(p["driver_number"], p["lap_number"]) for p in pits}
    # In-laps also follow from stint boundaries (some sessions have stints but no `pit` rows).
    last_stint: dict[int, int] = {
        int(d): int(g["Stint"].max()) for d, g in st.groupby("DriverNumber")  # type: ignore[arg-type]
    }
    pit_laps |= {
        (int(r.DriverNumber), int(r.s_end))  # type: ignore[arg-type]
        for r in st.itertuples()
        if int(r.Stint) != last_stint[int(r.DriverNumber)]  # type: ignore[arg-type]
    }
    in_pit = [(d, n) in pit_laps for d, n in zip(df["DriverNumber"], df["LapNumber"], strict=True)]
    df["IsPitLap"] = df["is_pit_out_lap"].fillna(False).astype(bool) | pd.Series(in_pit, index=df.index)

    df["TrackStatus"] = _track_status(df["lap_start"], df["lap_end"], _status_windows(pd.DataFrame(race_control)))

    # Weather: nearest sample at or before the lap start.
    if weather:
        w = pd.DataFrame(weather)
        w["date"] = _ts(w["date"])
        w = w.sort_values("date").rename(columns={
            "track_temperature": "TrackTemp", "air_temperature": "AirTemp",
            "humidity": "Humidity", "rainfall": "Rainfall", "wind_speed": "WindSpeed"})
        wcols = ["date", "TrackTemp", "AirTemp", "Humidity", "Rainfall", "WindSpeed"]
        timed = df[df["lap_start"].notna()].sort_values("lap_start")
        untimed = df[df["lap_start"].isna()]  # no start time: weather stays missing
        timed = pd.merge_asof(timed, w[wcols], left_on="lap_start", right_on="date", direction="backward")
        df = pd.concat([timed, untimed], ignore_index=True)
        df["Rainfall"] = df["Rainfall"].astype(float)

    # Driver names and teams.
    drv = pd.DataFrame(drivers).drop_duplicates("driver_number").rename(
        columns={"driver_number": "DriverNumber", "name_acronym": "Driver", "team_name": "Team"})
    df = df.merge(drv[["DriverNumber", "Driver", "Team"]], on="DriverNumber", how="left")

    df["Year"] = race.year
    df["Event"] = race.event
    df["RaceId"] = race.race_id
    cols = [c for c in ["RaceId", "Year", "Event", "Driver", "DriverNumber", "Team", "LapNumber",
                        "LapTimeS", "Stint", "Compound", "TyreLife", "IsPitLap", "TrackStatus",
                        "TrackTemp", "AirTemp", "Humidity", "Rainfall", "WindSpeed"] if c in df.columns]
    return df[cols].sort_values(["DriverNumber", "LapNumber"]).reset_index(drop=True)


class OpenF1Source:
    """`DataSource` backed by the OpenF1 API."""

    name = "openf1"

    def __init__(self, client: OpenF1Client | None = None) -> None:
        self.client = client or OpenF1Client()

    def _session_key(self, race: RaceRef) -> int:
        meetings = self.client.get("meetings", year=race.year, meeting_name=race.event)
        meetings = [m for m in meetings if not m.get("is_cancelled")]
        if len(meetings) != 1:
            raise OpenF1Error(f"expected 1 meeting for {race.race_id}, found {len(meetings)}")
        sessions = self.client.get(
            "sessions", meeting_key=meetings[0]["meeting_key"], session_name=race.session)
        if len(sessions) != 1:
            raise OpenF1Error(f"expected 1 '{race.session}' session, found {len(sessions)}")
        return int(sessions[0]["session_key"])

    def load_race_laps(self, race: RaceRef) -> pd.DataFrame:
        key = self._session_key(race)
        get = self.client.get
        return build_lap_table(
            race,
            laps=get("laps", session_key=key),
            stints=get("stints", session_key=key),
            pits=get("pit", session_key=key),
            race_control=get("race_control", session_key=key),
            weather=get("weather", session_key=key),
            drivers=get("drivers", session_key=key),
        )

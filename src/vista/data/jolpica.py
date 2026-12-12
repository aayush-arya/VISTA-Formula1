"""Jolpica-F1 source (Ergast-compatible) for official race results.

Verified against the project's own docs (README, docs/rate_limits.md, TERMS.md; read 2026-12-12):
base URL `https://api.jolpi.ca/ergast/f1`; unauthenticated limits are 4 requests/second burst and
500 requests/hour sustained, with a `Retry-After` header on HTTP 429 (limits are stated to
decrease in future). Data is under CC BY-NC-SA 4.0 and free for non-commercial use only.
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

BASE_URL = "https://api.jolpi.ca/ergast/f1"
SUSTAINED_PER_HOUR = 500
RESULT_COLUMNS = [
    "RaceId", "Round", "Driver", "DriverNumber", "Team", "GridPosition", "FinalPosition",
    "Status", "Points", "LapsCompleted",
]


class JolpicaError(HttpSourceError):
    pass


class JolpicaClient(CachedJsonClient):
    """Stays below the documented limits: 1 request/second and at most 450 requests/hour."""

    def __init__(
        self,
        cache_dir: Path | str = "data/cache/jolpica",
        min_interval_s: float = 1.0,
        hourly_budget: int = 450,
        max_retries: int = 5,
        client: httpx.Client | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        super().__init__(
            BASE_URL, cache_dir, min_interval_s, hourly_budget, max_retries, client, sleep, clock
        )

    def table(self, path: str, **params: Any) -> dict[str, Any]:
        try:
            data = self.get_json(path, **params)
        except HttpSourceError as exc:
            raise JolpicaError(str(exc)) from exc
        return data["MRData"]


def parse_results(race: RaceRef, round_number: int, mr_data: dict[str, Any]) -> pd.DataFrame:
    races = mr_data["RaceTable"]["Races"]
    if len(races) != 1:
        raise JolpicaError(f"expected 1 race for {race.race_id}, got {len(races)}")
    rows = []
    for r in races[0]["Results"]:
        rows.append({
            "RaceId": race.race_id,
            "Round": round_number,
            "Driver": r["Driver"]["code"],
            "DriverNumber": int(r["number"]),
            "Team": r["Constructor"]["name"],
            "GridPosition": int(r["grid"]),
            "FinalPosition": int(r["position"]),
            "Status": r["status"],
            "Points": float(r["points"]),
            "LapsCompleted": int(r["laps"]),
        })
    return pd.DataFrame(rows, columns=RESULT_COLUMNS)


class JolpicaSource:
    """Official race results (positions, grid, status, laps completed). Not a lap-time source."""

    name = "jolpica"

    def __init__(self, client: JolpicaClient | None = None) -> None:
        self.client = client or JolpicaClient()

    def round_number(self, race: RaceRef) -> int:
        data = self.client.table(f"/{race.year}/races.json", limit=100)
        matches = [r for r in data["RaceTable"]["Races"] if r["raceName"] == race.event]
        if len(matches) != 1:
            raise JolpicaError(f"expected 1 race named {race.event!r} in {race.year}, got {len(matches)}")
        return int(matches[0]["round"])

    def race_results(self, race: RaceRef) -> pd.DataFrame:
        rnd = self.round_number(race)
        data = self.client.table(f"/{race.year}/{rnd}/results.json", limit=100)
        return parse_results(race, rnd, data)

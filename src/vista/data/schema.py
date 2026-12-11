"""Typed records shared by all data sources.

`LAP_TABLE_COLUMNS` is the contract between data sources and the models: every `DataSource`
must return a lap table with (at least) these columns. Optional columns may be missing.
"""
from __future__ import annotations

from dataclasses import dataclass

REQUIRED_LAP_COLUMNS: tuple[str, ...] = (
    "RaceId", "Year", "Event", "Driver", "DriverNumber", "LapNumber", "LapTimeS",
    "Compound", "TyreLife", "IsPitLap", "TrackStatus",
)
OPTIONAL_LAP_COLUMNS: tuple[str, ...] = (
    "Team", "Stint", "Position", "IsAccurate", "Deleted", "TrackTemp", "AirTemp", "Humidity",
    "Rainfall", "WindSpeed",
)


@dataclass(frozen=True)
class RaceRef:
    """Identifies one race session in a source-independent way."""

    year: int
    event: str  # e.g. "Italian Grand Prix"
    session: str = "Race"

    @property
    def race_id(self) -> str:
        return f"{self.year}_{self.event.replace(' ', '_')}"


def missing_columns(columns: list[str]) -> list[str]:
    """Return required lap-table columns absent from `columns`."""
    present = set(columns)
    return [c for c in REQUIRED_LAP_COLUMNS if c not in present]

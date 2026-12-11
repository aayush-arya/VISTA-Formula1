"""The DataSource interface: lets lap data come from interchangeable providers."""
from __future__ import annotations

from typing import Protocol

import pandas as pd

from vista.data.schema import RaceRef


class DataSource(Protocol):
    """A provider of race lap tables. Implementations must not require a paid login by default."""

    name: str

    def load_race_laps(self, race: RaceRef) -> pd.DataFrame:
        """Return one row per driver lap with the columns in `schema.REQUIRED_LAP_COLUMNS`."""
        ...

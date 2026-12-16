"""Small SYNTHETIC lap tables for evaluation tests. Fictional drivers, not real F1 data."""
from __future__ import annotations

import numpy as np
import pandas as pd

DRIVERS = [("AAA", 1), ("BBB", 2), ("CCC", 3), ("DDD", 4)]


def synthetic_race(race_id: str, seed: int, n_laps: int = 24, pit_lap: int = 12,
                   sc_laps: frozenset[int] = frozenset({8, 9})) -> pd.DataFrame:
    """Four drivers, one stop each (SOFT then HARD), a safety car, tyre wear of 0.06 s per lap."""
    rng = np.random.default_rng(seed)
    rows = []
    for i, (drv, num) in enumerate(DRIVERS):
        for lap in range(1, n_laps + 1):
            stint = 1 if lap <= pit_lap else 2
            life = lap if stint == 1 else lap - pit_lap
            compound = "SOFT" if stint == 1 else "HARD"
            base = 90.0 + 0.4 * i + (0.5 if compound == "HARD" else 0.0)
            t = base + 0.06 * life + rng.normal(0, 0.05) + (6.0 if lap in sc_laps else 0.0)
            pit = lap in (pit_lap, pit_lap + 1)
            rows.append({
                "RaceId": race_id, "Driver": drv, "DriverNumber": num, "LapNumber": lap,
                "LapTimeS": round(t + (20.0 if pit else 0.0), 3), "Stint": stint,
                "Compound": compound, "TyreLife": life, "IsPitLap": pit,
                "TrackStatus": "4" if lap in sc_laps else "1",
            })
    return pd.DataFrame(rows)


def pool(n: int = 3, n_laps: int = 24) -> dict[str, pd.DataFrame]:
    return {f"2099_Test_GP_{i}": synthetic_race(f"2099_Test_GP_{i}", seed=i, n_laps=n_laps)
            for i in range(1, n + 1)}

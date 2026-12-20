"""SYNTHETIC races for the strategy-question tests. Fictional drivers, not real F1 data.

Eight cars, car k is 0.1 s per lap slower than car k-1. Three cars pit on lap 20 (out-lap) while the
car just ahead of each stays out until lap 23, so every race holds three undercut attempts whose
outcome follows from `bonus` (the time gained per lap on fresh tyres)."""
from __future__ import annotations

import pandas as pd

N = 40
DRIVERS = [f"D{k:02d}" for k in range(8)]
LATE = 38
PAIRS = {"D03": [20], "D02": [23], "D05": [20], "D04": [23], "D07": [20], "D06": [23]}


def race(race_id: str, bonus: float) -> pd.DataFrame:
    stops = {d: [LATE] for d in DRIVERS} | PAIRS
    rows = []
    for k, d in enumerate(DRIVERS):
        outs = sorted(stops[d])
        for lap in range(1, N + 1):
            stint = 1 + sum(o <= lap for o in outs)
            started = max([o for o in outs if o <= lap], default=0)
            t = 90.0 + 0.1 * k + (20.0 if lap in outs else 0.0) - (bonus if stint > 1 and lap not in outs else 0.0)
            rows.append({
                "RaceId": race_id, "Driver": d, "DriverNumber": k + 1, "LapNumber": lap, "LapTimeS": t,
                "Stint": float(stint), "Compound": "SOFT" if stint == 1 else "HARD",
                "TyreLife": float(lap - started), "IsPitLap": lap in outs or lap + 1 in outs,
                "TrackStatus": "1", "Rainfall": 0.0,
            })
    return pd.DataFrame(rows)


def races(n: int = 12) -> dict[str, pd.DataFrame]:
    """Half the races reward the stopper (success), half do not."""
    return {f"2099_Undercut_GP_{i:02d}": race(f"2099_Undercut_GP_{i:02d}", 1.0 if i % 2 else 0.0)
            for i in range(n)}

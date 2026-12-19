"""Count safety-car, virtual-safety-car and red-flag periods per race.

Reads the development races (data/processed/laps) and the safety-car races
(data/processed/safety_car_laps). The held-out race is always excluded: there is deliberately no
option to include it.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vista.data.track_events import summarize  # noqa: E402

DIRS = [Path("data/processed/laps"), Path("data/processed/safety_car_laps")]


def load_races(dirs: list[Path], holdout: str | None) -> dict[str, pd.DataFrame]:
    races: dict[str, pd.DataFrame] = {}
    for d in dirs:
        for f in sorted(d.glob("*.parquet")):
            if f.stem != holdout:
                races[f.stem] = pd.read_parquet(f, columns=["Driver", "LapNumber", "TrackStatus"])
    return races


def main() -> None:
    holdout = yaml.safe_load(Path("configs/races.yaml").read_text(encoding="utf-8")).get(
        "holdout_race_id"
    )
    table = summarize(load_races(DIRS, holdout))
    pd.set_option("display.width", 200)
    print(table.to_string(index=False))
    n = len(table)
    with_sc = int((table["sc_events"] > 0).sum())
    print(
        f"\n{n} races (held-out {holdout} excluded): {with_sc} with a safety car, "
        f"{int(table['sc_events'].sum())} safety-car periods over {int(table['sc_laps'].sum())} laps; "
        f"{int(table['vsc_events'].sum())} virtual-safety-car periods; "
        f"{int(table['laps'].sum())} race laps in total."
    )


if __name__ == "__main__":
    main()

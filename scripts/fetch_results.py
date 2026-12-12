"""Download official results (Jolpica) for configured races and cross-check the lap tables."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vista.data.jolpica import JolpicaSource  # noqa: E402
from vista.data.schema import RaceRef  # noqa: E402
from vista.data.validation import compare_laps_to_results  # noqa: E402


def main() -> None:
    cfg = yaml.safe_load(Path("configs/races.yaml").read_text(encoding="utf-8"))
    out = Path("data/processed/results")
    out.mkdir(parents=True, exist_ok=True)
    source = JolpicaSource()
    for r in cfg["races"]:
        race = RaceRef(r["year"], r["event"])
        results = source.race_results(race)
        results.to_parquet(out / f"{race.race_id}.parquet", index=False)
        laps_path = Path("data/processed/laps") / f"{race.race_id}.parquet"
        line = f"{race.race_id}: {len(results)} classified rows"
        if laps_path.exists():
            cmp = compare_laps_to_results(pd.read_parquet(laps_path), results)
            both = cmp.dropna(subset=["table_laps", "LapsCompleted"])
            bad = both[both["lap_gap"].abs() > 1]
            only_one = cmp[cmp[["table_laps", "LapsCompleted"]].isna().any(axis=1)]
            line += (f"; drivers matched {len(both)}/{len(cmp)}, gap==0 for {int((both['lap_gap'] == 0).sum())},"
                     f" |gap|>1 for {len(bad)}, unmatched {len(only_one)}")
            print(line)
            if len(bad):
                print(bad[["Driver", "table_laps", "LapsCompleted", "lap_gap", "Status"]].to_string(index=False))
        else:
            print(line + " (no lap table to compare)")


if __name__ == "__main__":
    main()

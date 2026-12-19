"""Leave-one-race-out evaluation of the safety-car hazard model (development races only).

Reads the five development races and the sixteen safety-car races; the held-out race is dropped by
`load_races` and cannot be requested. Prints the results and writes reports/safety_car_loro.csv.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vista.data.track_events import load_races  # noqa: E402
from vista.models.safety_car import (  # noqa: E402
    FEATURE_SETS,
    hazard_table,
    lap_one_rate,
    loro,
    loro_predictions,
    paired_race_bootstrap,
)

DIRS = [Path("data/processed/laps"), Path("data/processed/safety_car_laps")]


def main() -> None:
    cfg = yaml.safe_load(Path("configs/races.yaml").read_text(encoding="utf-8"))
    holdout, seed = cfg.get("holdout_race_id"), int(cfg.get("seed", 0))
    tables = {k: hazard_table(v) for k, v in load_races(DIRS, holdout).items()}
    later = pd.concat([t[~t["first_lap"]] for t in tables.values()])
    print(f"{len(tables)} races (held-out {holdout} excluded), seed {seed}")
    print(f"after lap 1: {len(later)} at-risk laps, {int(later['onset'].sum())} safety-car starts")

    k, n, lo, hi = lap_one_rate(tables)
    print(f"\nlap 1: a safety car started in {k} of {n} races = {k / n:.1%} (exact 95% CI {lo:.1%} to {hi:.1%})")

    res = loro(tables)
    res.to_csv(Path("reports") / "safety_car_loro.csv", index=False)
    print("\nlaps after the first, leave one race out (lower is better):")
    print(f"{'model':18} {'log loss/lap':>13} {'Brier/lap':>11}   log-loss vs constant (95% CI over races)")
    for name in FEATURE_SETS:
        r = res[res["model"] == name]
        laps = r["laps"].sum()
        line = f"{name:18} {r['logloss_sum'].sum() / laps:13.5f} {r['brier_sum'].sum() / laps:11.5f}"
        if name != "constant":
            d = paired_race_bootstrap(res, name, seed=seed)
            line += f"   {d['difference']:+.5f}  [{d['lo']:+.5f}, {d['hi']:+.5f}]"
        print(line)

    print("\nbetter than constant on how many races (log loss):")
    const = res[res["model"] == "constant"].set_index("race_id")["logloss_sum"]
    for name in list(FEATURE_SETS)[1:]:
        m = res[res["model"] == name].set_index("race_id")["logloss_sum"]
        print(f"  {name:18} {int((m < const).sum())} of {len(m)}")

    print("\nreliability of progress+yellow (leave-one-race-out predictions, 3 equal-size risk bins):")
    preds = loro_predictions(tables, FEATURE_SETS["progress+yellow"])
    preds["bin"] = pd.qcut(preds["p"].rank(method="first"), 3, labels=["low", "mid", "high"])
    for b, g in preds.groupby("bin", observed=True):
        print(f"  {b:5} laps {len(g):4d}  mean predicted {g['p'].mean():.4f}  observed {g['onset'].mean():.4f}  events {int(g['onset'].sum())}")
    print(f"  all   laps {len(preds):4d}  mean predicted {preds['p'].mean():.4f}  observed {preds['onset'].mean():.4f}")
    yl = later[later["yellow_prev"]]
    print(f"\nlaps after a yellow-flag lap: {len(yl)}, safety-car starts on them: {int(yl['onset'].sum())}; "
          f"other laps: {len(later) - len(yl)}, starts {int(later['onset'].sum()) - int(yl['onset'].sum())}")
    print(f"mean predicted over all laps vs observed rate {later['onset'].mean():.4f}: {np.round(preds['p'].mean(), 4)}")


if __name__ == "__main__":
    main()

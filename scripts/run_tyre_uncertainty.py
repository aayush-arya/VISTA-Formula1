"""Bootstrap CIs and a feature ablation for the tyre baseline (development races only)."""
from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vista.evaluation.uncertainty import across_race_summary, per_race_intervals  # noqa: E402
from vista.models.tyre_baseline import (  # noqa: E402
    BASE_FEATURES,
    add_features,
    clean_laps,
    loro_predictions,
)

N_BOOT = 2000
FEATURE_SETS = {
    "tyre_only": ["TyreLife"] + [c for c in BASE_FEATURES if c.startswith("is_")],
    "base": BASE_FEATURES,
    "base+TrackTemp": BASE_FEATURES + ["TrackTemp"],
    "base+Rainfall": BASE_FEATURES + ["Rainfall"],
    "base+TrackTemp+Rainfall": BASE_FEATURES + ["TrackTemp", "Rainfall"],
}


def main() -> None:
    cfg = yaml.safe_load(Path("configs/races.yaml").read_text(encoding="utf-8"))
    holdout, seed = cfg.get("holdout_race_id"), int(cfg.get("seed", 0))
    files = [f for f in sorted(Path("data/processed/laps").glob("*.parquet")) if f.stem != holdout]
    print(f"development races: {[f.stem for f in files]}  held out (unused): {holdout}  seed={seed}")
    df = add_features(clean_laps(pd.concat([pd.read_parquet(f) for f in files], ignore_index=True)))

    pd.set_option("display.width", 200)
    results = {}
    for name, feats in FEATURE_SETS.items():
        preds = loro_predictions(df, seed=seed, features=feats)
        per_race = per_race_intervals(preds, n_boot=N_BOOT, seed=seed)
        results[name] = (per_race, across_race_summary(per_race, seed=seed))

    per_race, summary = results["base+TrackTemp+Rainfall"]
    print("\n== Default feature set (base+TrackTemp+Rainfall): per race, 95% driver-cluster CI ==")
    cols = ["race", "model", "mae_s", "mae_lo", "mae_hi", "diff_vs_baseline", "diff_lo", "diff_hi", "ci_excludes_zero"]
    print(per_race[cols].round(3).to_string(index=False))
    print("\n== Across races (bootstrap over races, n small: read with care) ==")
    print(summary.round(3).to_string(index=False))

    print("\n== Ablation: mean MAE over races [95% CI over races], races better than constant ==")
    rows = []
    for name, (_, summ) in results.items():
        for r in summ.itertuples():
            rows.append({"features": name, "model": r.model, "mean_mae_s": round(r.mean_mae_s, 3),
                         "ci": f"[{r.ci_lo:.2f}, {r.ci_hi:.2f}]",
                         "races_better": getattr(r, "races_better_than_baseline", "")})
    abl = pd.DataFrame(rows)
    print(abl.to_string(index=False))
    Path("reports").mkdir(exist_ok=True)
    per_race.to_csv("reports/tyre_uncertainty_per_race.csv", index=False)
    abl.to_csv("reports/tyre_feature_ablation.csv", index=False)


if __name__ == "__main__":
    main()

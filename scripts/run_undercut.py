"""Leave-one-race-out evaluation of the undercut model (development races only).

Reads the five development races and the sixteen safety-car races; the held-out race is dropped by
`load_races` and cannot be requested. Prints the results and writes reports/undercut_loro.csv.
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.stats import beta

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vista.data.pit_events import LAP_COLUMNS, undercut_attempts  # noqa: E402
from vista.data.track_events import load_races  # noqa: E402
from vista.models.undercut import (  # noqa: E402
    FEATURE_SETS,
    fit_undercut,
    loro,
    loro_predictions,
    paired_race_bootstrap,
)

DIRS = [Path("data/processed/laps"), Path("data/processed/safety_car_laps")]
MODEL = "gap+age+progress"  # the model, named before the run; the others are comparisons


def main() -> None:
    cfg = yaml.safe_load(Path("configs/races.yaml").read_text(encoding="utf-8"))
    holdout, seed = cfg.get("holdout_race_id"), int(cfg.get("seed", 0))
    races = load_races(DIRS, holdout, columns=tuple(LAP_COLUMNS))
    tables: dict[str, pd.DataFrame] = {}
    excluded: dict[str, int] = {}
    for rid, laps in races.items():
        tables[rid], ex = undercut_attempts(laps, rid)
        for k, v in ex.reasons.items():
            excluded[k] = excluded.get(k, 0) + v
    allx = pd.concat(tables.values(), ignore_index=True)
    with_attempts = {k: t for k, t in tables.items() if len(t)}
    k, n = int(allx["success"].sum()), len(allx)
    print(f"{len(races)} races (held-out {holdout} excluded), seed {seed}")
    print(f"{n} undercut attempts in {len(with_attempts)} races; {len(races) - len(with_attempts)} races have none")
    print("\nleft out (candidate stops and cars, so the loss of data is visible):")
    for why, c in sorted(excluded.items(), key=lambda kv: -kv[1]):
        print(f"  {c:5d}  {why}")
    lo, hi = float(beta.ppf(0.025, k, n - k + 1)), float(beta.ppf(0.975, k + 1, n - k))
    print(f"\nthe stopping car ended ahead in {k} of {n} attempts = {k / n:.1%} (exact 95% CI {lo:.1%} to {hi:.1%})")
    print("attempts per race:", {r[5:]: len(t) for r, t in with_attempts.items()})

    res = loro(tables)
    res.to_csv(Path("reports") / "undercut_loro.csv", index=False)
    print("\nleave one race out (lower is better), per attempt:")
    print(f"{'model':18} {'log loss':>9} {'Brier':>8}   log-loss vs constant (95% CI over races)")
    for name in FEATURE_SETS:
        r = res[res["model"] == name]
        total = r["n"].sum()
        line = f"{name:18} {r['logloss_sum'].sum() / total:9.4f} {r['brier_sum'].sum() / total:8.4f}"
        if name != "constant":
            d = paired_race_bootstrap(res, name, seed=seed, n_col="n")
            line += f"   {d['difference']:+.4f}  [{d['lo']:+.4f}, {d['hi']:+.4f}]"
        print(line)
    print("\nbetter than constant on how many races (log loss):")
    const = res[res["model"] == "constant"].set_index("race_id")["logloss_sum"]
    for name in list(FEATURE_SETS)[1:]:
        m = res[res["model"] == name].set_index("race_id")["logloss_sum"]
        print(f"  {name:18} {int((m < const).sum())} of {len(m)}")

    print(f"\nreliability of {MODEL} (leave-one-race-out predictions, 3 equal-size bins):")
    preds = loro_predictions(tables, FEATURE_SETS[MODEL])
    preds["bin"] = pd.qcut(preds["p"].rank(method="first"), 3, labels=["low", "mid", "high"])
    for b, g in preds.groupby("bin", observed=True):
        print(f"  {b:5} attempts {len(g):3d}  mean predicted {g['p'].mean():.3f}  observed {g['success'].mean():.3f}")

    full = fit_undercut(list(tables.values()), FEATURE_SETS[MODEL], list(tables))
    if full.model is not None:
        scaler, clf = full.model.named_steps["scale"], full.model.named_steps["clf"]
        coef = clf.coef_[0] / scaler.scale_
        print("\nfitted on all development races (per unit of each feature):")
        for name, c in zip(full.feature_names, coef, strict=True):
            print(f"  {name:10} {c:+.3f} log-odds")
    print(f"  base rate {full.base_rate:.3f}, usable {full.is_usable}")
    print("\nexamples (age_diff 0, progress 0.3):", {g: round(full.p_success(g, 0.0, 0.3), 2) for g in (0.5, 1.5, 2.5)})
    print("mean predicted over all attempts vs observed:", round(float(preds["p"].mean()), 3), round(float(preds["success"].mean()), 3))
    print("gap tercile success rates (observed):", {
        f"{a:.1f}-{b:.1f}s": f"{g['success'].mean():.2f} (n={len(g)})"
        for (a, b), g in ((r, allx[(allx.gap_s >= r[0]) & (allx.gap_s < r[1] + 1e-9)]) for r in [(0, 1), (1, 2), (2, 3)])
    })
    _ = np  # keep numpy imported for numeric printing helpers


if __name__ == "__main__":
    main()

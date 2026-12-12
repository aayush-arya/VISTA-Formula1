"""Bootstrap uncertainty for leave-one-race-out results.

Laps from the same driver in one race are strongly correlated, so resampling individual laps
would give intervals that are too narrow. We resample whole drivers (cluster bootstrap) within a
race. Averages over races are resampled over races; with few races those intervals are very wide
and are reported with the race count so they are not over-read.
"""
from __future__ import annotations

import numpy as np
import pandas as pd


def _intervals(samples: np.ndarray, alpha: float) -> tuple[float, float]:
    lo, hi = np.quantile(samples, [alpha / 2, 1 - alpha / 2])
    return float(lo), float(hi)


def cluster_bootstrap_mean(
    values: np.ndarray, clusters: np.ndarray, n_boot: int = 2000, seed: int = 0, alpha: float = 0.05
) -> tuple[float, float, float]:
    """Mean of `values` with a percentile CI from resampling whole clusters."""
    values = np.asarray(values, dtype=float)
    _, inv = np.unique(clusters, return_inverse=True)
    sums = np.bincount(inv, weights=values)
    counts = np.bincount(inv).astype(float)
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(sums), size=(n_boot, len(sums)))
    boot = sums[idx].sum(axis=1) / counts[idx].sum(axis=1)
    lo, hi = _intervals(boot, alpha)
    return float(values.mean()), lo, hi


def per_race_intervals(
    preds: pd.DataFrame, baseline: str = "constant", n_boot: int = 2000, seed: int = 0
) -> pd.DataFrame:
    """MAE per (race, model) with driver-cluster CIs, plus the paired difference to `baseline`.

    `diff_vs_baseline` is MAE(model) - MAE(baseline) on the same laps and the same resampled
    drivers; negative means the model is better. `ci_excludes_zero` flags a clear difference.
    """
    p = preds.assign(abs_err=(preds["y"] - preds["pred"]).abs())
    rows = []
    for race, g in p.groupby("RaceId", sort=True):
        base = g[g["model"] == baseline].set_index(["Driver", "LapNumber"])["abs_err"]
        for model, m in g.groupby("model", sort=False):
            mae, lo, hi = cluster_bootstrap_mean(m["abs_err"].to_numpy(), m["Driver"].to_numpy(), n_boot, seed)
            row = {"race": race, "model": model, "mae_s": mae, "mae_lo": lo, "mae_hi": hi,
                   "n_laps": len(m)}
            if model != baseline:
                mi = m.set_index(["Driver", "LapNumber"])["abs_err"]
                joined = pd.concat([mi.rename("m"), base.rename("b")], axis=1).dropna().reset_index()
                d, dlo, dhi = cluster_bootstrap_mean(
                    (joined["m"] - joined["b"]).to_numpy(), joined["Driver"].to_numpy(), n_boot, seed)
                row |= {"diff_vs_baseline": d, "diff_lo": dlo, "diff_hi": dhi,
                        "ci_excludes_zero": bool(dlo > 0 or dhi < 0)}
            rows.append(row)
    return pd.DataFrame(rows)


def across_race_summary(
    per_race: pd.DataFrame, n_boot: int = 5000, seed: int = 0, alpha: float = 0.05
) -> pd.DataFrame:
    """Mean MAE over races per model with a bootstrap-over-races CI (wide when races are few)."""
    rng = np.random.default_rng(seed)
    rows = []
    for model, g in per_race.groupby("model", sort=False):
        vals = g["mae_s"].to_numpy()
        boot = vals[rng.integers(0, len(vals), size=(n_boot, len(vals)))].mean(axis=1)
        lo, hi = _intervals(boot, alpha)
        row = {"model": model, "mean_mae_s": float(vals.mean()), "ci_lo": lo, "ci_hi": hi,
               "n_races": len(vals)}
        if "diff_vs_baseline" in g:
            diffs = g["diff_vs_baseline"].dropna().to_numpy()
            row["races_better_than_baseline"] = int((diffs < 0).sum())
        rows.append(row)
    return pd.DataFrame(rows)

import numpy as np
import pandas as pd

from vista.evaluation.uncertainty import (
    across_race_summary,
    cluster_bootstrap_mean,
    per_race_intervals,
)


def test_cluster_bootstrap_is_deterministic_and_brackets_the_mean():
    rng = np.random.default_rng(0)
    clusters = np.repeat(np.arange(20), 30)
    values = rng.normal(1.0, 0.5, size=600)
    a = cluster_bootstrap_mean(values, clusters, n_boot=500, seed=1)
    b = cluster_bootstrap_mean(values, clusters, n_boot=500, seed=1)
    assert a == b
    mean, lo, hi = a
    assert lo < mean < hi


def test_cluster_ci_is_wider_than_naive_when_clusters_are_correlated():
    rng = np.random.default_rng(0)
    offsets = rng.normal(0, 1.0, size=10)  # strong per-driver effect
    clusters = np.repeat(np.arange(10), 50)
    values = offsets[clusters] + rng.normal(0, 0.1, size=500)
    _, lo, hi = cluster_bootstrap_mean(values, clusters, n_boot=1000, seed=2)
    naive_se = values.std(ddof=1) / np.sqrt(len(values))
    assert (hi - lo) > 4 * 1.96 * naive_se


def make_preds(model_noise):
    rng = np.random.default_rng(3)
    rows = []
    for race in ["r1", "r2"]:
        for drv in "ABCDEF":
            for lap in range(2, 22):
                y = rng.normal(0, 1)
                rows.append((race, drv, lap, "constant", y, 0.0))
                rows.append((race, drv, lap, "good", y, y + rng.normal(0, model_noise)))
    return pd.DataFrame(rows, columns=["RaceId", "Driver", "LapNumber", "model", "y", "pred"])


def test_paired_difference_detects_a_clearly_better_model():
    res = per_race_intervals(make_preds(0.05), n_boot=400, seed=0)
    good = res[res["model"] == "good"]
    assert (good["diff_vs_baseline"] < 0).all()
    assert good["ci_excludes_zero"].all()
    assert res[res["model"] == "constant"]["diff_vs_baseline"].isna().all()


def test_across_race_summary_counts_races_better_than_baseline():
    res = per_race_intervals(make_preds(0.05), n_boot=200, seed=0)
    summary = across_race_summary(res, n_boot=500, seed=0)
    row = summary[summary["model"] == "good"].iloc[0]
    assert row["n_races"] == 2 and row["races_better_than_baseline"] == 2

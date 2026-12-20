"""Chance that an undercut works: the stopping car ends up ahead of the car it was chasing.

An attempt is built by `vista.data.pit_events` and its features are all known when the stopping
car comes in: the gap to the car ahead, the difference in tyre age and how far through the race it
is. Whether the car ahead later responds is NOT known then, so the probability is an average over
how rivals behave. See docs/model_cards/undercut.md for the data and its limits.

Settings fixed before any result was looked at: the four feature sets below, an L2 logistic
regression with C = 1 on standardised features, tyre-age difference clipped to +-20 laps, and
probabilities held inside [0.02, 0.98].
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from vista.models.safety_car import paired_race_bootstrap

__all__ = [
    "AGE_CLIP", "DEFAULT_FEATURES", "FEATURE_SETS", "MIN_ATTEMPTS", "PROB_BOUNDS", "UndercutModel", "fit_undercut",
    "loro", "loro_predictions", "paired_race_bootstrap",
]

AGE_CLIP = 20.0
PROB_BOUNDS = (0.02, 0.98)
# A model is offered only with at least this many attempts, and some of each outcome. With fewer
# it would describe the handful of races it happened to see.
MIN_ATTEMPTS = 30
MIN_PER_OUTCOME = 5

DEFAULT_FEATURES = "gap+age+progress"  # the model named before any result was seen
FEATURE_SETS: dict[str, list[str]] = {
    "constant": [],
    "gap": ["gap_s"],
    "gap+age": ["gap_s", "age_diff"],
    "gap+age+progress": ["gap_s", "age_diff", "progress"],
}


def _prepare(attempts: pd.DataFrame, features: list[str]) -> np.ndarray:
    x = attempts[features].astype(float).copy()
    if "age_diff" in x:
        x["age_diff"] = x["age_diff"].clip(-AGE_CLIP, AGE_CLIP)
    return x.to_numpy()


@dataclass(frozen=True)
class UndercutModel:
    feature_names: list[str]
    base_rate: float  # (successes + 0.5) / (attempts + 1)
    n_attempts: int
    n_success: int
    model: Pipeline | None  # None when constant (no features, or only one outcome seen)
    trained_on: list[str] = field(default_factory=list)

    @property
    def is_usable(self) -> bool:
        failures = self.n_attempts - self.n_success
        return (
            self.n_attempts >= MIN_ATTEMPTS
            and self.n_success >= MIN_PER_OUTCOME
            and failures >= MIN_PER_OUTCOME
        )

    def predict(self, attempts: pd.DataFrame) -> np.ndarray:
        if self.model is None or not self.feature_names:
            p = np.full(len(attempts), self.base_rate)
        else:
            p = self.model.predict_proba(_prepare(attempts, self.feature_names))[:, 1]
        return np.clip(p, *PROB_BOUNDS)

    def p_success(self, gap_s: float, age_diff: float, progress: float) -> float:
        row = pd.DataFrame(
            {"gap_s": [gap_s], "age_diff": [age_diff], "progress": [progress]}
        )
        return float(self.predict(row)[0])


def fit_undercut(
    tables: list[pd.DataFrame], features: list[str], race_ids: list[str] | None = None
) -> UndercutModel:
    """Fit on whole races. `tables` are `undercut_attempts` outputs, one per race."""
    if race_ids is not None and len(race_ids) != len(tables):
        raise ValueError("race_ids must have one entry per table")
    attempts = pd.concat(tables, ignore_index=True) if tables else pd.DataFrame()
    if attempts.empty:
        raise ValueError("no undercut attempts to fit")
    y = attempts["success"].to_numpy(dtype=bool)
    n, k = len(y), int(y.sum())
    pipe: Pipeline | None = None
    if features and 0 < k < n:
        pipe = Pipeline([("scale", StandardScaler()), ("clf", LogisticRegression(C=1.0))])
        pipe.fit(_prepare(attempts, features), y)
    return UndercutModel(
        feature_names=list(features), base_rate=(k + 0.5) / (n + 1.0), n_attempts=n, n_success=k,
        model=pipe, trained_on=sorted(race_ids) if race_ids is not None else [],
    )


def loro(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Leave one whole race out. One row per (race with attempts, feature set).

    Columns: race_id, model, n, successes, logloss_sum, brier_sum (sums over the held-out race's
    attempts, so they can be pooled or bootstrapped across races).
    """
    rows = []
    for held, test in tables.items():
        if test.empty:
            continue
        train = [t for k, t in tables.items() if k != held]
        y = test["success"].to_numpy(dtype=float)
        for name, feats in FEATURE_SETS.items():
            p = fit_undercut(train, feats).predict(test)
            rows.append(
                {
                    "race_id": held, "model": name, "n": len(test), "successes": int(y.sum()),
                    "logloss_sum": float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).sum()),
                    "brier_sum": float(((p - y) ** 2).sum()),
                }
            )
    return pd.DataFrame(rows)


def loro_predictions(tables: dict[str, pd.DataFrame], features: list[str]) -> pd.DataFrame:
    """The leave-one-race-out probability for every attempt, with its outcome."""
    parts = []
    for held, test in tables.items():
        if test.empty:
            continue
        p = fit_undercut([t for k, t in tables.items() if k != held], features).predict(test)
        parts.append(
            pd.DataFrame(
                {"race_id": held, "p": p, "success": test["success"].to_numpy(dtype=bool)}
            )
        )
    return pd.concat(parts, ignore_index=True)

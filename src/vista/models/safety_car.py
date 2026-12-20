"""Per-lap safety-car onset probability: a rough prior, not a forecast.

The target is "a safety car period starts on this lap". Laps where a safety car or red flag is
already running on the previous lap are not at risk (one cannot start while another runs) and are
left out. Lap 1 is modelled on its own, because first-lap incidents are a different mechanism:
5 of the 15 safety cars in the 21 development races start on lap 1.

For laps after the first, a constant rate is compared with a small logistic regression on race
progress and "was there a yellow flag on the previous lap". Everything is evaluated by leaving one
whole race out, never one lap, and the intervals resample whole races. With 10 events after lap 1
this is a very small-data model; see docs/model_cards/safety_car.md for what that means.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.stats import beta
from sklearn.linear_model import LogisticRegression

from vista.data.track_events import lap_flags, safety_car_events

PROB_FLOOR = 1e-4  # keeps log loss finite; far below any rate seen in the data
# A model fitted on fewer safety-car starts than this after lap 1 is refused by the copilot and the
# API. Without it, a fit on races that happen to hold no safety car would report a tiny "chance"
# that only reflects the lack of events.
MIN_LATER_EVENTS = 5
FEATURE_SETS: dict[str, list[str]] = {
    "constant": [],
    "progress": ["progress"],
    "yellow": ["yellow_prev"],
    "progress+yellow": ["progress", "yellow_prev"],
}


def hazard_table(laps: pd.DataFrame) -> pd.DataFrame:
    """One row per lap at risk of a safety-car onset, with what was known at the start of the lap.

    Columns: lap, progress (lap / race length, which is known in advance), first_lap,
    yellow_prev (a yellow flag on the previous lap, any driver) and onset (the label).
    """
    flags = lap_flags(laps)
    total = int(flags.index.max())
    onsets = {p.first_lap for p in safety_car_events(flags)}
    neutral = (flags["safety_car"] | flags["red_flag"]).to_dict()
    yellow = flags["yellow"].to_dict()
    unknown = flags["unknown"].to_dict()
    rows = []
    for lap in range(1, total + 1):
        if lap not in flags.index:
            continue
        if unknown.get(lap) or (lap > 1 and unknown.get(lap - 1)):
            continue  # a lap with no usable status cannot be labelled
        if lap > 1 and neutral.get(lap - 1, False):
            continue  # a safety car or red flag is already running
        rows.append(
            {
                "lap": lap,
                "progress": lap / total,
                "first_lap": lap == 1,
                "yellow_prev": bool(lap > 1 and yellow.get(lap - 1, False)),
                "onset": lap in onsets,
            }
        )
    return pd.DataFrame(rows, columns=["lap", "progress", "first_lap", "yellow_prev", "onset"])


def _clip(p: np.ndarray) -> np.ndarray:
    return np.clip(p, PROB_FLOOR, 1.0 - PROB_FLOOR)


def jeffreys(events: int, trials: int) -> float:
    """Rate with half an event added to each side, so a rate is never exactly 0 or 1."""
    return (events + 0.5) / (trials + 1.0)


@dataclass
class SafetyCarHazard:
    start_probability: float  # a safety car starts on lap 1
    base_rate: float  # constant per-lap rate after lap 1
    feature_names: list[str]
    model: LogisticRegression | None
    n_races: int
    n_start_events: int
    n_later_events: int
    n_later_laps: int
    trained_on: list[str] = field(default_factory=list)  # race ids, when the caller supplied them

    @property
    def n_events(self) -> int:
        return self.n_start_events + self.n_later_events

    @property
    def is_usable(self) -> bool:
        """Enough safety-car starts after lap 1 to say anything at all."""
        return self.n_later_events >= MIN_LATER_EVENTS

    def onset_probability(self, lap: int, progress: float, yellow_prev: bool = False) -> float:
        """Probability that a safety car period starts on this lap, given none is running."""
        if lap < 1:
            raise ValueError("lap must be at least 1")
        if lap == 1:
            return self.start_probability
        row = pd.DataFrame([{"progress": progress, "yellow_prev": float(yellow_prev)}])
        return float(self.predict(row)[0])

    def predict(self, rows: pd.DataFrame) -> np.ndarray:
        """Probabilities for rows of laps after the first (columns progress, yellow_prev)."""
        if self.model is None:
            return np.full(len(rows), self.base_rate)
        x = rows[self.feature_names].astype(float)
        return _clip(self.model.predict_proba(x)[:, 1])

    def p_within(self, laps_ahead: int, lap: int, total_laps: int, yellow_prev: bool = False) -> float:
        """Chance of at least one onset in the next `laps_ahead` laps, starting at `lap`.

        An approximation: the next lap uses the real yellow-flag state, later laps assume none, and
        laps are treated as independent.
        """
        if laps_ahead < 1:
            raise ValueError("laps_ahead must be at least 1")
        stay = 1.0
        for i in range(laps_ahead):
            n = lap + i
            if n > total_laps:
                break
            stay *= 1.0 - self.onset_probability(n, n / total_laps, yellow_prev and i == 0)
        return 1.0 - stay


def fit_hazard(
    tables: list[pd.DataFrame], features: list[str], race_ids: list[str] | None = None
) -> SafetyCarHazard:
    """Fit on whole races. `tables` are `hazard_table` outputs, one per race."""
    if not tables:
        raise ValueError("no races to fit")
    if race_ids is not None and len(race_ids) != len(tables):
        raise ValueError("race_ids must have one entry per table")
    data = pd.concat(tables, ignore_index=True)
    first, later = data[data["first_lap"]], data[~data["first_lap"]]
    start_events = int(first["onset"].sum())
    later_events = int(later["onset"].sum())
    base = jeffreys(later_events, len(later))
    model = None
    if features and 0 < later_events < len(later):
        model = LogisticRegression(C=1.0, max_iter=1000)
        model.fit(later[features].astype(float), later["onset"].astype(int))
    return SafetyCarHazard(
        start_probability=jeffreys(start_events, len(first)),
        base_rate=base,
        feature_names=features,
        model=model,
        n_races=len(tables),
        n_start_events=start_events,
        n_later_events=later_events,
        n_later_laps=len(later),
        trained_on=sorted(race_ids) if race_ids is not None else [],
    )


def loro(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Leave one whole race out. One row per (race, feature set) for laps after the first lap.

    Columns: race_id, model, laps, events, logloss_sum, brier_sum. The sums are over the held-out
    race's at-risk laps, so they can be pooled or bootstrapped across races.
    """
    rows = []
    for held, test in tables.items():
        train = [t for k, t in tables.items() if k != held]
        later = test[~test["first_lap"]]
        y = later["onset"].to_numpy(dtype=float)
        for name, feats in FEATURE_SETS.items():
            p = fit_hazard(train, feats).predict(later)
            rows.append(
                {
                    "race_id": held,
                    "model": name,
                    "laps": len(later),
                    "events": int(y.sum()),
                    "logloss_sum": float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).sum()),
                    "brier_sum": float(((p - y) ** 2).sum()),
                }
            )
    return pd.DataFrame(rows)


def loro_predictions(tables: dict[str, pd.DataFrame], features: list[str]) -> pd.DataFrame:
    """The leave-one-race-out probability for every at-risk lap after lap 1, with its label."""
    parts = []
    for held, test in tables.items():
        later = test[~test["first_lap"]]
        p = fit_hazard([t for k, t in tables.items() if k != held], features).predict(later)
        parts.append(
            pd.DataFrame(
                {
                    "race_id": held,
                    "lap": later["lap"].to_numpy(),
                    "p": p,
                    "onset": later["onset"].to_numpy(dtype=bool),
                }
            )
        )
    return pd.concat(parts, ignore_index=True)


def lap_one_rate(tables: dict[str, pd.DataFrame]) -> tuple[int, int, float, float]:
    """(races with a lap-1 safety car, races, exact 95% lower, upper) over the given races."""
    k = sum(int(t.loc[t["first_lap"], "onset"].sum()) for t in tables.values())
    n = sum(int(t["first_lap"].sum()) for t in tables.values())
    lo = 0.0 if k == 0 else float(beta.ppf(0.025, k, n - k + 1))
    hi = 1.0 if k == n else float(beta.ppf(0.975, k + 1, n - k))
    return k, n, lo, hi


def paired_race_bootstrap(
    results: pd.DataFrame, model: str, baseline: str = "constant", metric: str = "logloss_sum",
    draws: int = 4000, seed: int = 0, n_col: str = "laps",
) -> dict[str, float]:
    """Mean per-observation difference (model minus baseline), 95% interval resampling races.

    `n_col` names the column holding each race's number of observations (laps here).

    Negative favours the model. Whole races are the unit that is resampled, because laps within a
    race share their weather, track and incidents.
    """
    a = results[results["model"] == model].set_index("race_id")
    b = results[results["model"] == baseline].set_index("race_id")
    races = a.index.to_numpy()
    delta = (a[metric] - b.loc[races, metric]).to_numpy()
    laps = a[n_col].to_numpy(dtype=float)
    point = float(delta.sum() / laps.sum())
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, len(races), size=(draws, len(races)))
    boot = delta[idx].sum(axis=1) / laps[idx].sum(axis=1)
    lo, hi = np.quantile(boot, [0.025, 0.975])
    return {"difference": point, "lo": float(lo), "hi": float(hi)}

"""A fitted lap-time-delta model for the copilot's prediction tool.

This wraps the development baseline (linear regression on tyre age, race progress, compound and
rainfall). It is NOT a validated tyre-degradation model: see docs/model_cards/tyre_baseline.md.
The fitted object records which races it was trained on so a prediction can be traced to its data.
"""
from __future__ import annotations

from dataclasses import dataclass

import pandas as pd
from sklearn.linear_model import LinearRegression

from vista.models.tyre_baseline import COMPOUNDS, add_features, clean_laps, feature_list

MIN_TRAINING_LAPS = 30


@dataclass
class FittedDegradation:
    features: list[str]
    medians: pd.Series
    model: LinearRegression
    trained_on: list[str]
    n_training_laps: int

    def predict_delta_s(
        self, tyre_life: int, race_progress: float, compound: str, rainfall: float = 0.0
    ) -> float:
        """Predicted lap time minus the race's reference pace, in seconds."""
        if compound not in COMPOUNDS:
            raise ValueError(f"unknown compound {compound!r}")
        row = {"TyreLife": float(tyre_life), "RaceProgress": float(race_progress),
               "Rainfall": float(rainfall)}
        row.update({f"is_{c}": float(compound == c) for c in COMPOUNDS})
        x = pd.DataFrame([row]).reindex(columns=self.features)
        return float(self.model.predict(x.fillna(self.medians))[0])


def fit_degradation(laps: pd.DataFrame) -> FittedDegradation:
    """Fit on the given races only. `laps` needs the lap-table columns plus RaceId."""
    data = add_features(clean_laps(laps))
    if len(data) < MIN_TRAINING_LAPS:
        raise ValueError(f"need at least {MIN_TRAINING_LAPS} clean laps, got {len(data)}")
    feats = feature_list(data)
    medians = data[feats].median()
    model = LinearRegression().fit(data[feats].fillna(medians), data["DeltaS"])
    return FittedDegradation(
        features=feats, medians=medians, model=model,
        trained_on=sorted(data["RaceId"].unique()), n_training_laps=len(data),
    )

"""Tyre degradation baselines evaluated with leave-one-race-out validation.

Target: lap time delta (seconds) relative to a per-race reference pace.
Splitting by race, never by lap, avoids leakage between correlated laps.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.linear_model import LinearRegression
from sklearn.metrics import mean_absolute_error, mean_squared_error

COMPOUNDS = ["SOFT", "MEDIUM", "HARD", "INTERMEDIATE", "WET"]
DRY_COMPOUNDS = ["SOFT", "MEDIUM", "HARD"]
BASE_FEATURES = ["TyreLife", "RaceProgress"] + [f"is_{c}" for c in COMPOUNDS]
# TrackTemp was dropped from the defaults after EXP-004: with few training races it acts as a
# race fingerprint and made the linear model worse (0.851 s to 0.893 s mean MAE).
OPTIONAL_FEATURES = ["Rainfall"]


def clean_laps(df: pd.DataFrame, dry_only: bool = True, drop_first_lap: bool = True) -> pd.DataFrame:
    """Keep representative racing laps: green flag, accurate, not in/out laps.

    By default also drops lap 1 (standing start) and laps on intermediate/wet tyres, because the
    reference pace and degradation model describe dry running only.
    """
    ok = df["LapTimeS"].notna() & df["Compound"].isin(DRY_COMPOUNDS if dry_only else COMPOUNDS)
    if drop_first_lap:
        ok &= df["LapNumber"] > 1
    ok &= ~df["IsPitLap"].astype(bool)
    if "IsAccurate" in df:
        ok &= df["IsAccurate"].fillna(False).astype(bool)
    if "Deleted" in df:
        ok &= ~df["Deleted"].fillna(False).astype(bool)
    if "TrackStatus" in df:
        ok &= df["TrackStatus"].astype(str).eq("1")
    return df[ok].reset_index(drop=True)


def add_features(df: pd.DataFrame) -> pd.DataFrame:
    d = df.copy()
    d["RaceProgress"] = d["LapNumber"] / d.groupby("RaceId")["LapNumber"].transform("max")

    def reference(s: pd.Series) -> float:
        return float(s.nsmallest(max(int(len(s) * 0.25), 1)).median())

    refs = d.groupby("RaceId")["LapTimeS"].apply(reference)
    d["RefLapS"] = d["RaceId"].map(refs)
    d["DeltaS"] = d["LapTimeS"] - d["RefLapS"]
    for c in COMPOUNDS:
        d[f"is_{c}"] = (d["Compound"] == c).astype(int)
    if "Rainfall" in d:
        d["Rainfall"] = d["Rainfall"].astype(float)
    return d


def feature_list(df: pd.DataFrame) -> list[str]:
    return BASE_FEATURES + [c for c in OPTIONAL_FEATURES if c in df.columns]


def _model(kind: str, seed: int = 0):
    if kind == "linear":
        return LinearRegression()
    if kind == "gbr":
        return GradientBoostingRegressor(
            n_estimators=200, max_depth=3, learning_rate=0.05, random_state=seed
        )
    raise ValueError(kind)


def loro_predictions(
    df: pd.DataFrame,
    kinds=("constant", "linear", "gbr"),
    seed: int = 0,
    features: list[str] | None = None,
) -> pd.DataFrame:
    """Leave-one-race-out predictions, one row per held-out lap and model.

    Medians used for imputation are computed on the training races only.
    """
    feats = features if features is not None else feature_list(df)
    parts = []
    for held in sorted(df["RaceId"].unique()):
        train, test = df[df["RaceId"] != held], df[df["RaceId"] == held]
        med = train[feats].median()
        Xtr, Xte = train[feats].fillna(med), test[feats].fillna(med)
        ytr, yte = train["DeltaS"], test["DeltaS"]
        for kind in kinds:
            if kind == "constant":
                pred = np.full(len(yte), ytr.mean())
            else:
                pred = _model(kind, seed).fit(Xtr, ytr).predict(Xte)
            parts.append(pd.DataFrame({
                "RaceId": held, "Driver": test["Driver"].to_numpy(),
                "LapNumber": test["LapNumber"].to_numpy(), "model": kind,
                "y": yte.to_numpy(), "pred": pred,
            }))
    return pd.concat(parts, ignore_index=True)


def loro_eval(
    df: pd.DataFrame,
    kinds=("constant", "linear", "gbr"),
    seed: int = 0,
    features: list[str] | None = None,
) -> pd.DataFrame:
    """Leave-one-race-out evaluation. Returns MAE and RMSE per held-out race."""
    preds = loro_predictions(df, kinds, seed, features)
    rows = []
    for (held, kind), g in preds.groupby(["RaceId", "model"], sort=True):
        rows.append({
            "held_out_race": held,
            "model": kind,
            "mae_s": mean_absolute_error(g["y"], g["pred"]),
            "rmse_s": mean_squared_error(g["y"], g["pred"]) ** 0.5,
            "n_laps": len(g),
        })
    out = pd.DataFrame(rows)
    order = {k: i for i, k in enumerate(kinds)}
    return out.sort_values(
        ["held_out_race", "model"], key=lambda c: c.map(order) if c.name == "model" else c
    ).reset_index(drop=True)

import numpy as np
import pandas as pd

from vista.models.tyre_baseline import add_features, clean_laps, feature_list, loro_eval


def synthetic_laps(n_races=3, laps=50, seed=0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    rows = []
    for r in range(n_races):
        base = 85 + 5 * r
        for drv, comp in [("AAA", "SOFT"), ("BBB", "MEDIUM")]:
            rate = 0.10 if comp == "SOFT" else 0.05
            for lap in range(1, laps + 1):
                rows.append({
                    "RaceId": f"race{r}", "Driver": drv, "LapNumber": lap,
                    "Compound": comp, "TyreLife": lap, "IsPitLap": False,
                    "IsAccurate": True, "Deleted": False, "TrackStatus": "1",
                    "TrackTemp": 30 + rng.normal(), "Rainfall": False,
                    "LapTimeS": base + rate * lap - 0.03 * lap + rng.normal(0, 0.15),
                })
    return pd.DataFrame(rows)


def test_clean_laps_drops_pit_and_flagged_laps():
    df = synthetic_laps()
    n_first_laps = int((df["LapNumber"] == 1).sum())
    df.loc[5, "IsPitLap"] = True
    df.loc[6, "TrackStatus"] = "4"
    assert len(clean_laps(df)) == len(df) - n_first_laps - 2


def test_clean_laps_drops_lap_one_and_wet_tyres_by_default():
    df = synthetic_laps()
    df.loc[10, "Compound"] = "INTERMEDIATE"
    assert (clean_laps(df)["LapNumber"] > 1).all()
    assert "INTERMEDIATE" not in set(clean_laps(df)["Compound"])
    assert "INTERMEDIATE" in set(clean_laps(df, dry_only=False)["Compound"])


def test_loro_is_reproducible_for_a_seed():
    df = add_features(clean_laps(synthetic_laps()))
    a, b = loro_eval(df, seed=3), loro_eval(df, seed=3)
    assert a.equals(b)


def test_loro_models_beat_constant_baseline():
    df = add_features(clean_laps(synthetic_laps()))
    res = loro_eval(df)
    assert set(res["model"]) == {"constant", "linear", "gbr"}
    assert res["held_out_race"].nunique() == 3
    mean = res.groupby("model")["mae_s"].mean()
    assert mean["linear"] < mean["constant"]
    assert mean["gbr"] < mean["constant"]


def test_default_features_exclude_track_temperature():
    df = add_features(clean_laps(synthetic_laps()))
    assert "TrackTemp" in df.columns
    assert "TrackTemp" not in feature_list(df)

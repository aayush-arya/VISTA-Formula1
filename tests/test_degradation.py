"""Fitted degradation wrapper. Laps are HAND-BUILT SYNTHETIC data, not real races."""
import pandas as pd
import pytest

from vista.models.degradation import fit_degradation


def _laps(race_id: str, base: float, slope: float, n: int = 40) -> pd.DataFrame:
    rows = []
    for lap in range(2, n + 2):
        life = lap - 1
        rows.append({
            "RaceId": race_id, "Driver": "AAA", "LapNumber": lap,
            "LapTimeS": base + slope * life, "Compound": "MEDIUM", "TyreLife": life,
            "IsPitLap": False, "TrackStatus": "1", "IsAccurate": True,
        })
    return pd.DataFrame(rows)


def test_fit_recovers_a_known_slope_and_records_training_races():
    fitted = fit_degradation(pd.concat([_laps("R1", 90.0, 0.05), _laps("R2", 92.0, 0.05)]))
    assert fitted.trained_on == ["R1", "R2"] and fitted.n_training_laps == 80
    early = fitted.predict_delta_s(5, 0.1, "MEDIUM")
    late = fitted.predict_delta_s(25, 0.1, "MEDIUM")
    assert late - early == pytest.approx(20 * 0.05, abs=0.05)


def test_unknown_compound_and_tiny_training_sets_are_rejected():
    fitted = fit_degradation(_laps("R1", 90.0, 0.05))
    with pytest.raises(ValueError, match="unknown compound"):
        fitted.predict_delta_s(5, 0.1, "SLICK")
    with pytest.raises(ValueError, match="at least"):
        fit_degradation(_laps("R1", 90.0, 0.05, n=5))

"""The undercut model over HAND-WRITTEN attempt tables. Not real race data."""
import numpy as np
import pandas as pd
import pytest

from vista.models.undercut import (
    AGE_CLIP,
    FEATURE_SETS,
    MIN_ATTEMPTS,
    PROB_BOUNDS,
    fit_undercut,
    loro,
    loro_predictions,
    paired_race_bootstrap,
)


def attempts(rows: list[tuple[float, float, float, bool]], race: str = "R") -> pd.DataFrame:
    """(gap_s, age_diff, progress, success) rows, with the columns `undercut_attempts` produces."""
    return pd.DataFrame(
        {
            "race_id": race, "driver": "A", "rival": "B", "decision_lap": 10,
            "gap_s": [r[0] for r in rows], "a_tyre_age": 10.0, "b_tyre_age": 10.0,
            "age_diff": [r[1] for r in rows], "progress": [r[2] for r in rows], "ref_lap": 14,
            "success": [r[3] for r in rows],
        }
    )


def gap_driven(n: int = 120, seed: int = 0, race: str = "R") -> pd.DataFrame:
    """Success becomes less likely as the gap grows: a real signal for the model to find."""
    rng = np.random.default_rng(seed)
    gap = rng.uniform(0.1, 3.0, n)
    ok = rng.uniform(size=n) < 1.0 / (1.0 + np.exp(2.5 * (gap - 1.5)))
    return attempts([(g, 0.0, 0.3, bool(o)) for g, o in zip(gap, ok, strict=True)], race)


def test_a_gap_that_drives_success_is_learned_and_a_bigger_gap_is_less_likely_to_work():
    m = fit_undercut([gap_driven()], FEATURE_SETS["gap"])
    assert m.model is not None
    close = m.p_success(0.3, 0.0, 0.3)
    far = m.p_success(2.8, 0.0, 0.3)
    assert far < 0.5 < close
    assert PROB_BOUNDS[0] <= far < close <= PROB_BOUNDS[1]


def test_the_constant_model_is_the_adjusted_base_rate_and_ignores_features():
    rows = [(1.0, 0.0, 0.3, True)] * 6 + [(1.0, 0.0, 0.3, False)] * 14
    m = fit_undercut([attempts(rows)], [])
    assert m.model is None and m.base_rate == pytest.approx((6 + 0.5) / (20 + 1))
    p = m.predict(attempts([(0.2, 9.0, 0.9, False), (2.9, -9.0, 0.1, True)]))
    assert p[0] == p[1] == pytest.approx(m.base_rate)


def test_with_only_one_outcome_seen_the_model_stays_constant_instead_of_failing():
    m = fit_undercut([attempts([(1.0, 0.0, 0.3, True)] * 12)], FEATURE_SETS["gap"])
    assert m.model is None and m.base_rate > 0.9
    assert 0.0 < m.predict(attempts([(1.0, 0.0, 0.3, True)]))[0] <= PROB_BOUNDS[1]


def test_tyre_age_difference_is_clipped_so_one_extreme_case_cannot_dominate():
    m = fit_undercut([gap_driven()], FEATURE_SETS["gap+age"])
    a = m.p_success(1.0, AGE_CLIP, 0.3)
    b = m.p_success(1.0, 1000.0, 0.3)
    c = m.p_success(1.0, -1000.0, 0.3)
    assert a == b  # everything beyond the clip is the same as the clip
    assert c == m.p_success(1.0, -AGE_CLIP, 0.3)


def test_the_probability_never_reaches_zero_or_one():
    m = fit_undercut([gap_driven(400)], FEATURE_SETS["gap"])
    assert PROB_BOUNDS[0] <= m.p_success(0.0, 0.0, 0.3)
    assert m.p_success(50.0, 0.0, 0.3) >= PROB_BOUNDS[0]
    assert m.p_success(0.0, 0.0, 0.3) <= PROB_BOUNDS[1]


def test_a_model_is_offered_only_with_enough_attempts_of_each_outcome():
    enough = attempts([(1.0, 0, 0.3, i % 2 == 0) for i in range(MIN_ATTEMPTS)])
    assert fit_undercut([enough], []).is_usable
    assert not fit_undercut([enough.head(MIN_ATTEMPTS - 1)], []).is_usable
    lopsided = attempts([(1.0, 0, 0.3, i < 3) for i in range(MIN_ATTEMPTS)])
    assert not fit_undercut([lopsided], []).is_usable  # only 3 successes


def test_it_remembers_which_races_it_was_fitted_on_and_refuses_nothing_or_a_mismatch():
    m = fit_undercut([gap_driven(race="b"), gap_driven(race="a")], [], race_ids=["b", "a"])
    assert m.trained_on == ["a", "b"] and m.n_attempts == 240
    with pytest.raises(ValueError, match="no undercut attempts"):
        fit_undercut([], [])
    with pytest.raises(ValueError, match="no undercut attempts"):
        fit_undercut([attempts([])], [])
    with pytest.raises(ValueError, match="one entry per table"):
        fit_undercut([gap_driven()], [], race_ids=["a", "b"])


def _races() -> dict[str, pd.DataFrame]:
    return {f"r{i}": gap_driven(40, seed=i, race=f"r{i}") for i in range(5)} | {"none": attempts([])}


def test_leave_one_race_out_scores_each_race_with_a_model_that_never_saw_it():
    tables = _races()
    res = loro(tables)
    assert set(res["race_id"]) == {f"r{i}" for i in range(5)}  # a race with no attempts is skipped
    assert set(res["model"]) == set(FEATURE_SETS)
    const = res[res["model"] == "constant"].set_index("race_id")
    held = "r2"
    others = [t for k, t in tables.items() if k != held]
    rate = fit_undercut(others, []).base_rate
    y = tables[held]["success"].to_numpy(dtype=float)
    expected = -(y * np.log(rate) + (1 - y) * np.log(1 - rate)).sum()
    assert const.loc[held, "logloss_sum"] == pytest.approx(expected)
    assert const.loc[held, "n"] == 40


def test_a_real_signal_beats_the_constant_out_of_sample_and_a_made_up_one_does_not():
    res = loro(_races())
    by = res.groupby("model")["logloss_sum"].sum()
    assert by["gap"] < by["constant"]
    rng = np.random.default_rng(1)
    noise = {
        f"n{i}": attempts([(float(rng.uniform(0.1, 3)), 0.0, 0.3, bool(rng.uniform() < 0.4))
                           for _ in range(40)], f"n{i}")
        for i in range(5)
    }
    res = loro(noise)
    by = res.groupby("model")["logloss_sum"].sum()
    assert by["gap"] > by["constant"] - 1.0  # no meaningful gain from a feature with no signal


def test_per_attempt_predictions_agree_with_the_per_race_sums():
    tables = _races()
    preds = loro_predictions(tables, FEATURE_SETS["gap"])
    y, p = preds["success"].to_numpy(dtype=float), preds["p"].to_numpy()
    res = loro(tables)
    sums = res[res["model"] == "gap"]
    assert len(preds) == int(sums["n"].sum())
    assert float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).sum()) == pytest.approx(
        float(sums["logloss_sum"].sum())
    )


def test_the_bootstrap_resamples_whole_races_and_is_repeatable():
    res = loro(_races())
    one = paired_race_bootstrap(res, "gap", seed=3, n_col="n")
    two = paired_race_bootstrap(res, "gap", seed=3, n_col="n")
    assert one == two and one["lo"] <= one["difference"] <= one["hi"]
    assert one["difference"] < 0  # the gap model is better per attempt

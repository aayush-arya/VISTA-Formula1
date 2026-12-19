"""Safety-car hazard model on small HAND-WRITTEN tables (not real races)."""
import numpy as np
import pandas as pd
import pytest

from vista.models.safety_car import (
    PROB_FLOOR,
    fit_hazard,
    hazard_table,
    jeffreys,
    lap_one_rate,
    loro,
    loro_predictions,
    paired_race_bootstrap,
)


def laps_from(statuses: list[str]) -> pd.DataFrame:
    """One driver, one status per lap."""
    return pd.DataFrame(
        {"Driver": "D", "LapNumber": range(1, len(statuses) + 1), "TrackStatus": statuses}
    )


def hz(rows: list[tuple[int, float, bool, bool, bool]]) -> pd.DataFrame:
    """A hazard table written by hand: (lap, progress, first_lap, yellow_prev, onset)."""
    return pd.DataFrame(rows, columns=["lap", "progress", "first_lap", "yellow_prev", "onset"])


def test_only_laps_that_can_start_a_safety_car_are_at_risk():
    #          1    2    3    4    5    6    7    8    9    10
    status = ["4", "4", "1", "1", "2", "1", "4", "4", "1", "1"]
    t = hazard_table(laps_from(status))
    assert t["lap"].tolist() == [1, 4, 5, 6, 7, 10]  # 2, 3, 8, 9 follow a running safety car
    assert t["onset"].tolist() == [True, False, False, False, True, False]
    assert t["first_lap"].tolist() == [True, False, False, False, False, False]
    assert t["yellow_prev"].tolist() == [False, False, False, True, False, False]
    assert t.loc[t["lap"] == 4, "progress"].item() == pytest.approx(0.4)


def test_a_red_flag_also_blocks_the_next_lap():
    t = hazard_table(laps_from(["1", "5", "1", "1"]))
    assert t["lap"].tolist() == [1, 2, 4]


def test_laps_with_no_usable_status_are_left_out_rather_than_called_green():
    t = hazard_table(laps_from(["1", "?", "1", "1"]))
    assert t["lap"].tolist() == [1, 4]  # lap 2 is unknown and lap 3 follows an unknown lap


def test_jeffreys_never_returns_zero_or_one():
    assert jeffreys(0, 100) == pytest.approx(0.5 / 101)
    assert 0 < jeffreys(0, 1) < jeffreys(1, 1) < 1


def test_fit_counts_the_start_rate_and_the_later_rate_separately():
    a = hz([(1, 0.1, True, False, True), (2, 0.2, False, False, False), (3, 0.3, False, False, True)])
    b = hz([(1, 0.1, True, False, False), (2, 0.2, False, False, False), (3, 0.3, False, False, False)])
    m = fit_hazard([a, b], [])
    assert m.start_probability == pytest.approx(jeffreys(1, 2))
    assert m.base_rate == pytest.approx(jeffreys(1, 4))
    assert (m.n_races, m.n_start_events, m.n_later_events, m.n_later_laps) == (2, 1, 1, 4)
    assert m.model is None


def _signal_table() -> pd.DataFrame:
    rows = [(1, 0.01, True, False, False)]
    rows += [(lap, 0.5, False, True, lap <= 31) for lap in range(2, 102)]  # 30 onsets in 100
    rows += [(lap, 0.5, False, False, lap <= 3) for lap in range(2, 102)]  # 2 onsets in 100
    return hz(rows)


def test_a_yellow_flag_that_precedes_most_onsets_raises_the_probability():
    m = fit_hazard([_signal_table()], ["progress", "yellow_prev"])
    assert m.model is not None
    after_yellow = m.onset_probability(50, 0.5, yellow_prev=True)
    quiet = m.onset_probability(50, 0.5, yellow_prev=False)
    assert after_yellow > 5 * quiet
    assert 0 < quiet < after_yellow < 1


def test_without_any_later_event_the_model_falls_back_to_the_constant_rate():
    t = hz([(1, 0.1, True, False, False), (2, 0.2, False, False, False), (3, 0.3, False, True, False)])
    m = fit_hazard([t], ["progress", "yellow_prev"])
    assert m.model is None
    assert m.onset_probability(3, 0.3, True) == pytest.approx(m.base_rate)


def test_lap_one_uses_the_start_probability_and_lap_zero_is_an_error():
    m = fit_hazard([_signal_table()], ["progress"])
    assert m.onset_probability(1, 0.0) == m.start_probability
    with pytest.raises(ValueError):
        m.onset_probability(0, 0.0)


def test_probability_of_an_onset_within_k_laps_is_one_minus_surviving_every_lap():
    m = fit_hazard([_signal_table()], [])  # constant rate after lap 1
    h = m.base_rate
    assert m.p_within(5, lap=10, total_laps=60) == pytest.approx(1 - (1 - h) ** 5)
    assert m.p_within(5, lap=58, total_laps=60) == pytest.approx(1 - (1 - h) ** 3)  # stops at the end
    with pytest.raises(ValueError):
        m.p_within(0, lap=10, total_laps=60)


def test_predictions_are_floored_so_log_loss_stays_finite():
    m = fit_hazard([_signal_table()], ["progress", "yellow_prev"])
    rows = pd.DataFrame({"progress": [0.0, 1.0], "yellow_prev": [False, False]})
    assert (m.predict(rows) >= PROB_FLOOR).all()


def test_a_model_remembers_which_races_it_was_fitted_on_and_whether_it_saw_enough_events():
    few = fit_hazard([_signal_table()], ["progress"], race_ids=["2023_B_GP"])
    assert few.trained_on == ["2023_B_GP"]
    assert few.n_events == few.n_start_events + few.n_later_events
    assert few.is_usable  # 32 onsets after lap 1 in the signal table
    quiet = hz([(n, n / 10, n == 1, False, False) for n in range(1, 11)])
    assert not fit_hazard([quiet, quiet], [], race_ids=["a", "b"]).is_usable  # no events at all
    one = hz([(n, n / 10, n == 1, False, n == 4) for n in range(1, 11)])
    assert not fit_hazard([one, quiet], []).is_usable  # one event is not enough either
    with pytest.raises(ValueError, match="one entry per table"):
        fit_hazard([quiet], [], race_ids=["a", "b"])


def test_fitting_nothing_is_an_error():
    with pytest.raises(ValueError):
        fit_hazard([], [])


def _three_races() -> dict[str, pd.DataFrame]:
    quiet = lambda: hz([(n, n / 10, n == 1, False, False) for n in range(1, 11)])  # noqa: E731
    eventful = hz([(n, n / 10, n == 1, False, n == 6) for n in range(1, 11)])
    return {"A": quiet(), "B": quiet(), "C": eventful}


def test_the_held_out_race_never_contributes_to_its_own_prediction():
    res = loro(_three_races())
    const = res[res["model"] == "constant"].set_index("race_id")
    # Holding out C: A and B have 18 later laps and no event, so the rate is jeffreys(0, 18). C has
    # 9 later laps and one event. If C leaked, the rate it is scored with would be higher.
    p = jeffreys(0, 18)
    expected_c = -(np.log(p) + 8 * np.log(1 - p))
    assert const.loc["C", "logloss_sum"] == pytest.approx(expected_c)
    # Holding out A: the other races hold C's single event over 18 later laps.
    q = jeffreys(1, 18)
    assert const.loc["A", "logloss_sum"] == pytest.approx(-9 * np.log(1 - q))
    assert const.loc["C", "events"] == 1 and const.loc["C", "laps"] == 9


def test_loro_scores_every_feature_set_on_every_race():
    res = loro(_three_races())
    assert len(res) == 3 * 4
    assert set(res["model"]) == {"constant", "progress", "yellow", "progress+yellow"}
    assert (res["laps"] == 9).all()


def test_bootstrap_of_identical_models_is_exactly_zero():
    res = loro(_three_races())
    out = paired_race_bootstrap(res, "constant", baseline="constant", seed=1)
    assert out == {"difference": 0.0, "lo": 0.0, "hi": 0.0}


def test_bootstrap_is_reproducible_and_resamples_whole_races():
    rows = []
    for race, delta in [("A", -1.0), ("B", -2.0), ("C", -1.5), ("D", -0.5)]:
        rows.append({"race_id": race, "model": "constant", "laps": 10, "events": 0,
                     "logloss_sum": 10.0, "brier_sum": 1.0})
        rows.append({"race_id": race, "model": "better", "laps": 10, "events": 0,
                     "logloss_sum": 10.0 + delta, "brier_sum": 1.0})
    res = pd.DataFrame(rows)
    one = paired_race_bootstrap(res, "better", seed=7)
    assert one == paired_race_bootstrap(res, "better", seed=7)
    assert one["difference"] == pytest.approx(-0.125)  # (-1 - 2 - 1.5 - 0.5) / 40
    assert one["hi"] < 0  # every race is better, so the whole interval stays below zero
    assert one["lo"] <= one["difference"] <= one["hi"]


def test_lap_one_rate_has_an_exact_interval_that_contains_the_rate():
    tables = {
        "A": hz([(1, 0.1, True, False, True)]),
        "B": hz([(1, 0.1, True, False, False)]),
        "C": hz([(1, 0.1, True, False, False)]),
    }
    k, n, lo, hi = lap_one_rate(tables)
    assert (k, n) == (1, 3) and 0 < lo < 1 / 3 < hi < 1
    k0, n0, lo0, hi0 = lap_one_rate({"A": tables["B"], "B": tables["C"]})
    assert (k0, n0, lo0) == (0, 2, 0.0) and 0 < hi0 < 1


def test_per_lap_predictions_agree_with_the_per_race_sums():
    tables = _three_races()
    for name, feats in {"constant": [], "progress+yellow": ["progress", "yellow_prev"]}.items():
        preds = loro_predictions(tables, feats)
        y, p = preds["onset"].to_numpy(dtype=float), preds["p"].to_numpy()
        res = loro(tables)
        sums = res[res["model"] == name]
        assert len(preds) == int(sums["laps"].sum())
        assert float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).sum()) == pytest.approx(
            float(sums["logloss_sum"].sum())
        )

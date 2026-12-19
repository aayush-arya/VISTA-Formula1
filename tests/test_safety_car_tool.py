"""The safety-car tool over HAND-WRITTEN lap tables and a hand-built model. Not real race data."""
import pandas as pd
import pytest

from vista.copilot.tools import ToolContext, build_registry
from vista.models.safety_car import MIN_LATER_EVENTS, fit_hazard

RACE = "2099_Hand_Written"
TOTAL = 30


def laps(status_by_lap: dict[int, str], total: int = TOTAL) -> pd.DataFrame:
    rows = [
        {"Driver": d, "LapNumber": n, "TrackStatus": status_by_lap.get(n, "1")}
        for d in ("AAA", "BBB")
        for n in range(1, total + 1)
    ]
    return pd.DataFrame(rows)


def table(onsets: set[int], n: int = 30) -> pd.DataFrame:
    # A yellow flag on the previous lap exactly where a safety car starts, so the model has a
    # real yellow-flag effect to learn (without one the two probabilities would be equal).
    rows = [(lap, lap / n, lap == 1, lap in onsets, lap in onsets) for lap in range(1, n + 1)]
    return pd.DataFrame(rows, columns=["lap", "progress", "first_lap", "yellow_prev", "onset"])


@pytest.fixture(scope="module")
def model():
    tables = [table({5, 10, 15, 20, 25}), table({6, 11, 16, 21, 26}), table({7, 12})]
    return fit_hazard(tables, ["progress", "yellow_prev"], race_ids=["x1", "x2", "x3"])


def registry(model_, frame: pd.DataFrame, *, safety_car: bool = True, demo: bool = False):
    def laps_for(race_id: str) -> pd.DataFrame:
        if race_id != RACE:
            raise LookupError(race_id)
        return frame

    return build_registry(
        ToolContext(laps_for=laps_for, safety_car=model_, is_demo=demo), safety_car=safety_car
    )


def call(reg, **args):
    return reg.call("predict_safety_car", {"race_id": RACE} | args)


def test_the_answer_is_the_models_probability_rounded_and_labelled(model):
    res = call(registry(model, laps({})), lap=10)
    assert res.ok
    d = res.data
    assert d["chance_next_lap_percent"] == round(100 * model.onset_probability(11, 11 / TOTAL, False), 1)
    assert d["chance_within_laps_ahead_percent"] == round(100 * model.p_within(10, 11, TOTAL, False), 1)
    assert d["laps_ahead"] == 10 and d["safety_car_running"] is False
    assert d["n_training_races"] == 3 and d["safety_car_starts_seen"] == model.n_events
    assert d["race_in_training_data"] is False  # the race is not one of x1..x3
    assert "not a forecast" in d["caveat"].lower() and "development" in d["model"].lower()


def test_a_yellow_flag_on_the_lap_is_what_the_model_is_told(model):
    plain = call(registry(model, laps({})), lap=10).data
    flagged = call(registry(model, laps({10: "2"})), lap=10).data
    assert flagged["yellow_flag_this_lap"] is True
    assert flagged["chance_next_lap_percent"] == round(100 * model.onset_probability(11, 11 / TOTAL, True), 1)
    assert flagged["chance_next_lap_percent"] != plain["chance_next_lap_percent"]


def test_nothing_after_the_asked_lap_can_leak_into_the_answer(model):
    before = call(registry(model, laps({})), lap=10).data
    with_future_safety_car = call(registry(model, laps({15: "4", 16: "4", 22: "2"})), lap=10).data
    assert before == with_future_safety_car


@pytest.mark.parametrize("status", ["4", "5"])
def test_while_a_safety_car_or_red_flag_runs_no_new_one_is_offered(model, status):
    d = call(registry(model, laps({10: status})), lap=10).data
    assert d["safety_car_running"] is True
    assert d["chance_next_lap_percent"] is None and d["chance_within_laps_ahead_percent"] is None
    assert "cannot start" in d["note"] and "how long" in d["note"]


def test_the_window_is_cut_short_at_the_end_of_the_race(model):
    d = call(registry(model, laps({})), lap=27, laps_ahead=10).data
    assert d["laps_ahead"] == TOTAL - 27


def test_the_last_lap_unknown_races_and_unknown_status_are_errors(model):
    reg = registry(model, laps({}))
    last = call(reg, lap=TOTAL)
    assert not last.ok and last.error_kind == "invalid"
    assert not reg.call("predict_safety_car", {"race_id": "nope", "lap": 5}).ok
    unknown = call(registry(model, laps({12: "?"})), lap=12)
    assert not unknown.ok and unknown.error_kind == "unavailable"
    assert unknown.error is not None and "unknown" in unknown.error


def test_a_race_the_model_was_fitted_on_is_flagged_as_in_sample(model):
    frame = laps({})
    inside = fit_hazard([table({5, 10, 15, 20, 25}), table({6, 11, 16, 21, 26})], [], race_ids=[RACE, "x"])
    assert call(registry(inside, frame), lap=5).data["race_in_training_data"] is True


def test_without_a_usable_model_the_tool_says_so_instead_of_guessing(model):
    none = call(registry(None, laps({})), lap=10)
    assert not none.ok and none.error_kind == "unavailable"
    assert none.error is not None and "no safety-car model" in none.error
    quiet = fit_hazard([table(set()), table(set())], [], race_ids=["a", "b"])
    assert quiet.n_later_events < MIN_LATER_EVENTS
    assert call(registry(quiet, laps({})), lap=10).error_kind == "unavailable"


def test_the_tool_is_opt_in_so_the_evaluation_tool_sets_do_not_change(model):
    default = {s.name for s in registry(model, laps({}), safety_car=False).specs()}
    assert default == {"get_race_state", "predict_degradation", "search_rules"}
    with_it = {s.name for s in registry(model, laps({}), safety_car=True).specs()}
    assert with_it == default | {"predict_safety_car"}

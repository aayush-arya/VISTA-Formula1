"""Undercut attempts over HAND-WRITTEN races whose outcomes follow from the numbers. Not real data."""
import numpy as np
import pandas as pd
import pytest

from vista.data.pit_events import COLUMNS, DTYPES, undercut_attempts

N = 40
DRIVERS = [f"D{k:02d}" for k in range(8)]  # D00 leads, each car is 0.1 s/lap slower than the one ahead
LATE = 38  # everyone not named in a scenario stops here, so no one is excluded as a one-stopper


def race(stops=None, *, bonus=1.0, status=None, rain=0.0, missing=(), retire=None, n=N):
    """Lap time = 90 + 0.1*k, +20 s on an out-lap, -`bonus` s on every other lap of a new stint."""
    stops = {d: [LATE] for d in DRIVERS} | (stops or {})
    rows = []
    for k, d in enumerate(DRIVERS):
        out_laps = sorted(stops[d])
        for lap in range(1, (retire.get(d, n) if retire else n) + 1):
            stint = 1 + sum(o <= lap for o in out_laps)
            started = max([o for o in out_laps if o <= lap], default=0)
            t = 90.0 + 0.1 * k
            if lap in out_laps:
                t += 20.0
            elif stint > 1:
                t -= bonus
            rows.append({
                "Driver": d, "LapNumber": lap, "LapTimeS": t, "Stint": float(stint),
                "TyreLife": float(lap - started), "TrackStatus": (status or {}).get(lap, "1"),
                "Rainfall": rain,
            })
    df = pd.DataFrame(rows)
    for d, lap in missing:
        df.loc[(df.Driver == d) & (df.LapNumber == lap), "LapTimeS"] = np.nan
    return df


# D03 stops on lap 19 (out-lap 20) while D02, 1.8 s ahead of it at the end of lap 18, stays out
# until its out-lap 23: three laps later.
UNDERCUT = {"D03": [20], "D02": [23]}


def one(df=None, **kw):
    attempts, ex = undercut_attempts(df if df is not None else race(UNDERCUT, **kw), "R")
    return attempts, ex


def test_a_clean_undercut_is_one_attempt_with_what_was_known_at_the_decision():
    attempts, _ = one()
    assert len(attempts) == 1
    a = attempts.iloc[0]
    assert (a["driver"], a["rival"], a["decision_lap"], a["ref_lap"]) == ("D03", "D02", 19, 24)
    assert a["gap_s"] == pytest.approx(0.1 * 18, abs=1e-3)  # D03 is 0.1 s/lap slower than D02
    assert (a["a_tyre_age"], a["b_tyre_age"], a["age_diff"]) == (18.0, 18.0, 0.0)
    assert a["progress"] == pytest.approx(19 / N)


def test_the_outcome_is_who_is_ahead_after_the_rival_has_stopped_too():
    assert bool(one(bonus=1.0)[0].iloc[0]["success"]) is True   # fresh tyres claw back the gap
    assert bool(one(bonus=0.0)[0].iloc[0]["success"]) is False  # no gain: still 1.8 s behind


def test_nothing_after_the_decision_can_change_what_the_model_sees():
    base = one()[0].iloc[0]
    df = race(UNDERCUT)
    late = (df.Driver == "D03") & (df.LapNumber >= 20)
    df.loc[late, "LapTimeS"] -= 5.0  # a very different future for the stopping car
    changed = one(df)[0].iloc[0]
    for col in ("gap_s", "a_tyre_age", "b_tyre_age", "age_diff", "progress", "decision_lap"):
        assert changed[col] == base[col]
    assert bool(changed["success"]) is True


@pytest.mark.parametrize(
    ("scenario", "reason"),
    [
        ({"D00": [20], "D03": [38]}, "A was leading"),
        ({"D05": [20], "D04": [23]}, None),  # control: another clean pair does give an attempt
    ],
)
def test_the_leader_has_nobody_to_undercut(scenario, reason):
    attempts, ex = undercut_attempts(race(scenario), "R")
    if reason:
        assert ex.reasons.get("stop: A was leading", 0) >= 1 and attempts.empty
    else:
        assert len(attempts) == 1


def test_a_car_more_than_three_seconds_ahead_is_not_an_undercut():
    # D03 is 0.1 s per lap slower than D02, so the gap at the end of lap n is 0.1 * n
    inside, _ = undercut_attempts(race({"D03": [31], "D02": [34]}), "R")  # 2.9 s at the end of lap 29
    assert len(inside) == 1 and inside.iloc[0]["gap_s"] == pytest.approx(2.9, abs=1e-3)
    outside, ex = undercut_attempts(race({"D03": [33], "D02": [36]}), "R")  # 3.1 s at the end of lap 31
    assert outside.empty and ex.reasons["stop: car ahead more than 3 s away"] >= 1


@pytest.mark.parametrize(
    ("scenario", "reason"),
    [
        ({"D03": [20], "D02": [20]}, "stop: car ahead stopped at the same time"),
        ({"D03": [20], "D02": [19]}, "stop: car ahead stopped at the same time"),  # B just stopped
        ({"D03": [12], "D02": [22]}, "stop: car ahead did not stop within 8 laps"),
        ({"D03": [20, 24], "D02": [23]}, "stop: A stopped again before the outcome"),
    ],
)
def test_attempts_the_definition_rules_out_are_counted_not_silently_dropped(scenario, reason):
    attempts, ex = undercut_attempts(race(scenario), "R")
    assert attempts.empty
    assert ex.reasons[reason] >= 1


@pytest.mark.parametrize("flag", ["4", "5", "6"])
def test_a_safety_car_red_flag_or_vsc_in_the_window_drops_the_attempt(flag):
    attempts, ex = undercut_attempts(race(UNDERCUT, status={21: flag}), "R")
    assert attempts.empty and ex.reasons["stop: safety car or red flag in the window"] == 1


def test_a_yellow_flag_in_the_window_is_allowed():
    assert len(undercut_attempts(race(UNDERCUT, status={21: "2"}), "R")[0]) == 1


def test_a_safety_car_outside_the_window_does_not_matter():
    assert len(undercut_attempts(race(UNDERCUT, status={30: "4"}), "R")[0]) == 1


def test_early_and_late_stops_are_left_out():
    attempts, ex = undercut_attempts(race({"D03": [3], "D02": [6]}), "R")
    assert attempts.empty and ex.reasons["stop: too early or too late"] >= 1


def test_a_car_with_a_missing_lap_time_is_ignored_and_a_driver_is_not_guessed_at():
    attempts, ex = undercut_attempts(race(UNDERCUT, missing=[("D03", 10)]), "R")
    assert attempts.empty and ex.reasons["driver: missing lap time or stint"] == 1


def test_a_car_that_ran_under_ninety_percent_of_the_race_is_ignored():
    attempts, ex = undercut_attempts(race(UNDERCUT, retire={"D03": 30}), "R")
    assert attempts.empty and ex.reasons["driver: ran under 90% of the race"] == 1


def test_a_car_that_retires_late_still_counts_and_does_not_invent_stops():
    attempts, ex = undercut_attempts(race(UNDERCUT, retire={"D07": 37}), "R")
    assert len(attempts) == 1  # D07 ran 92% of the race; its missing laps are not stops
    assert "driver: ran under 90% of the race" not in ex.reasons


def test_a_dry_race_finisher_with_one_stint_means_its_stops_are_missing_from_the_data():
    df = race(UNDERCUT)
    d02 = df.Driver == "D02"
    df.loc[d02, "Stint"] = 1.0  # D02's stop vanished from the data
    attempts, ex = undercut_attempts(df, "R")
    assert attempts.empty and ex.reasons["driver: dry-race finisher with one stint (stops missing)"] == 1


def test_in_the_wet_a_single_stint_is_believable_so_the_driver_is_kept():
    df = race(UNDERCUT, rain=1.0)
    df.loc[df.Driver == "D07", "Stint"] = 1.0
    attempts, ex = undercut_attempts(df, "R")
    assert "driver: dry-race finisher with one stint (stops missing)" not in ex.reasons
    assert len(attempts) == 1


def test_too_few_usable_cars_gives_an_empty_table_with_the_right_types():
    df = race(UNDERCUT)
    df = df[df.Driver.isin(DRIVERS[:5])]
    attempts, _ = undercut_attempts(df, "R")
    assert attempts.empty and list(attempts.columns) == COLUMNS
    assert dict(attempts.dtypes.astype(str)) == DTYPES
    both = pd.concat([attempts, one()[0]], ignore_index=True)
    assert both["gap_s"].dtype == np.float64  # joining an empty race does not turn columns to object


def test_a_rival_that_answers_the_very_next_lap_is_still_an_attempt_and_a_late_second_stop_is_not_in_the_way():
    quick, _ = undercut_attempts(race({"D03": [20], "D02": [21]}), "R")
    assert len(quick) == 1 and quick.iloc[0]["ref_lap"] == 22
    # A's second stop (out-lap 25) comes after the outcome lap (24), so the attempt stands
    later, _ = undercut_attempts(race({"D03": [20, 25], "D02": [23]}), "R")
    assert len(later) == 1 and later.iloc[0]["ref_lap"] == 24

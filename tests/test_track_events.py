"""Track-event derivation on small HAND-WRITTEN lap tables (not real races)."""
import pandas as pd
import pytest

from vista.data.track_events import (
    lap_flags,
    load_races,
    safety_car_events,
    summarize,
    virtual_safety_car_events,
)


def table(per_lap: dict[int, list[str]]) -> pd.DataFrame:
    rows = [
        {"RaceId": "x", "Driver": f"D{i}", "LapNumber": lap, "TrackStatus": code}
        for lap, codes in per_lap.items()
        for i, code in enumerate(codes)
    ]
    return pd.DataFrame(rows)


def test_any_driver_under_a_status_marks_the_lap():
    flags = lap_flags(table({1: ["1", "1"], 2: ["1", "4"], 3: ["6", "6"]}))
    assert flags["safety_car"].tolist() == [False, True, False]
    assert flags["virtual_safety_car"].tolist() == [False, False, True]


def test_consecutive_safety_car_laps_are_one_event_and_separate_runs_are_two():
    laps = {n: ["1", "1"] for n in range(1, 13)}
    for n in (3, 4, 5, 9):
        laps[n] = ["4", "1"]
    events = safety_car_events(lap_flags(table(laps)))
    assert [(e.first_lap, e.last_lap, e.laps) for e in events] == [(3, 5, 3), (9, 9, 1)]


def test_a_safety_car_running_into_a_red_flag_is_one_period():
    laps = {n: ["1"] for n in range(1, 11)}
    laps[4], laps[5], laps[6], laps[7] = ["4"], ["5"], ["5"], ["4"]
    events = safety_car_events(lap_flags(table(laps)))
    assert [(e.first_lap, e.last_lap) for e in events] == [(4, 7)]


def test_a_red_flag_with_no_safety_car_lap_is_not_a_safety_car_event():
    laps = {n: ["1"] for n in range(1, 6)}
    laps[3] = ["5"]
    assert safety_car_events(lap_flags(table(laps))) == []


def test_virtual_safety_cars_are_counted_separately_and_never_as_safety_cars():
    laps = {n: ["1"] for n in range(1, 8)}
    laps[2], laps[3], laps[6] = ["6"], ["6"], ["6"]
    flags = lap_flags(table(laps))
    assert safety_car_events(flags) == []
    assert [(e.first_lap, e.last_lap) for e in virtual_safety_car_events(flags)] == [(2, 3), (6, 6)]


def test_laps_where_every_status_is_unknown_are_flagged_not_treated_as_green():
    flags = lap_flags(table({1: ["1"], 2: ["?", "?"], 3: ["?", "1"]}))
    assert flags["unknown"].tolist() == [False, True, False]


def test_summary_has_one_row_per_race_with_event_counts():
    sc_race = table({1: ["1"], 2: ["4"], 3: ["4"], 4: ["1"], 5: ["6"]})
    plain = table({1: ["1"], 2: ["1"]})
    table_ = summarize({"b": plain, "a": sc_race})
    assert str(table_["first_sc_lap"].dtype) == "Int64"  # a missing lap stays missing, not NaN
    rows = {r["race_id"]: r for r in table_.to_dict("records")}
    a = rows["a"]
    assert (a["laps"], a["sc_events"], a["sc_laps"], a["first_sc_lap"], a["vsc_events"]) == (5, 1, 2, 2, 1)
    assert rows["b"]["sc_events"] == 0 and rows["b"]["first_sc_lap"] is None
    assert list(rows) == ["a", "b"]


def test_summary_of_no_races_is_an_empty_table_with_the_same_columns():
    out = summarize({})
    assert out.empty and "first_sc_lap" in out.columns


def test_empty_input_is_an_error():
    with pytest.raises(ValueError):
        lap_flags(pd.DataFrame(columns=["LapNumber", "TrackStatus"]))


def _save(folder, race_id):
    folder.mkdir(parents=True, exist_ok=True)
    table(
        {1: ["1"], 2: ["1"]}
    )[["Driver", "LapNumber", "TrackStatus"]].to_parquet(folder / f"{race_id}.parquet")


def test_load_races_never_returns_the_held_out_race(tmp_path):
    _save(tmp_path / "a", "2023_Dev_GP")
    _save(tmp_path / "b", "2023_Held_Out_GP")
    races = load_races([tmp_path / "a", tmp_path / "b"], holdout="2023_Held_Out_GP")
    assert list(races) == ["2023_Dev_GP"]


def test_load_races_rejects_the_same_race_in_two_folders(tmp_path):
    _save(tmp_path / "a", "2023_Dev_GP")
    _save(tmp_path / "b", "2023_Dev_GP")
    with pytest.raises(ValueError, match="more than one folder"):
        load_races([tmp_path / "a", tmp_path / "b"], holdout=None)

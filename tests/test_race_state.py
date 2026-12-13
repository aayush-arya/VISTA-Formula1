"""Race state tests. The lap table is HAND-WRITTEN example data, not real results."""
import pandas as pd
import pytest

from vista.data.race_state import compute_state


def laps():
    rows = []
    # AAA: 90, 90, 90 (leader); BBB: 91, 91, 91; CCC: 92, NaN (missing), 92
    for lap in (1, 2, 3):
        rows.append(("AAA", 1, lap, 90.0, "SOFT", lap, 1, "1" if lap != 3 else "4"))
        rows.append(("BBB", 2, lap, 91.0, "HARD", lap + 5, 1 if lap < 3 else 2, "1" if lap != 3 else "4"))
        rows.append(("CCC", 3, lap, None if lap == 2 else 92.0, "MEDIUM", lap, 1, "1" if lap != 3 else "4"))
    cols = ["Driver", "DriverNumber", "LapNumber", "LapTimeS", "Compound", "TyreLife", "Stint", "TrackStatus"]
    return pd.DataFrame(rows, columns=cols)


def test_positions_and_gaps_from_cumulative_time():
    s = compute_state(laps(), 2)
    assert [d.driver for d in s.drivers] == ["AAA", "BBB", "CCC"]
    assert s.drivers[1].gap_to_leader_s == 2.0 and s.drivers[1].gap_to_ahead_s == 2.0
    assert s.drivers[0].gap_to_ahead_s is None and s.drivers[0].position == 1


def test_missing_lap_time_is_estimated_and_flagged():
    s = compute_state(laps(), 2)
    ccc = s.drivers[2]
    assert ccc.estimated and ccc.last_lap_s is None
    assert ccc.gap_to_leader_s == pytest.approx(184.0 - 180.0)  # 92 + median(92) vs 90 + 90


def test_flag_and_pit_stops_and_tyres():
    s = compute_state(laps(), 3)
    assert s.flag == "SC"
    bbb = next(d for d in s.drivers if d.driver == "BBB")
    assert bbb.pit_stops == 1 and bbb.compound == "HARD" and bbb.tyre_life == 8


def test_unknown_lap_raises():
    with pytest.raises(ValueError):
        compute_state(laps(), 99)

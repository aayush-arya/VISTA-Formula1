"""OpenF1 adapter tests.

All fixtures below are HAND-WRITTEN, schema-conformant examples (field names per the OpenF1
docs). They are not real race data and must never be used to report results.
"""
import httpx
import pandas as pd
import pytest

from vista.data.openf1 import OpenF1Client, OpenF1Error, OpenF1Source, build_lap_table
from vista.data.schema import RaceRef, missing_columns

RACE = RaceRef(2023, "Test Grand Prix")
T0 = "2023-09-03T13:00:00+00:00"


def lap(driver, n, start_s, dur, pit_out=False):
    start = pd.Timestamp(T0) + pd.Timedelta(seconds=start_s)
    return {"driver_number": driver, "lap_number": n, "date_start": start.isoformat(),
            "lap_duration": dur, "is_pit_out_lap": pit_out}


LAPS = [lap(1, 1, 0, 90.0), lap(1, 2, 90, 89.0), lap(1, 3, 179, 95.0, pit_out=True),
        lap(1, 4, 274, None)]
STINTS = [
    {"driver_number": 1, "stint_number": 1, "lap_start": 1, "lap_end": 2, "compound": "soft",
     "tyre_age_at_start": 2},
    {"driver_number": 1, "stint_number": 2, "lap_start": 3, "lap_end": 4, "compound": "HARD",
     "tyre_age_at_start": 0},
]
PITS = [{"driver_number": 1, "lap_number": 2}]
DRIVERS = [{"driver_number": 1, "name_acronym": "AAA", "team_name": "Team A"}]
WEATHER = [{"date": T0, "track_temperature": 40.0, "air_temperature": 25.0, "humidity": 50.0,
            "rainfall": 0, "wind_speed": 1.0}]


def rc(offset_s, **kw):
    date = (pd.Timestamp(T0) + pd.Timedelta(seconds=offset_s)).isoformat()
    return {"date": date, "category": "Flag", "flag": None, "scope": None, "sector": None,
            "message": "", **kw}


def build(race_control=()):
    return build_lap_table(RACE, LAPS, STINTS, PITS, list(race_control), WEATHER, DRIVERS)


def test_required_columns_present():
    assert missing_columns(list(build().columns)) == []


def test_tyre_life_and_compound_from_stints():
    df = build()
    assert list(df["Compound"]) == ["SOFT", "SOFT", "HARD", "HARD"]
    assert list(df["TyreLife"]) == [2, 3, 0, 1]


def test_pit_laps_cover_in_and_out_laps():
    assert list(build()["IsPitLap"]) == [False, True, True, False]


def test_in_laps_derived_from_stints_when_pit_rows_missing():
    df = build_lap_table(RACE, LAPS, STINTS, [], [], WEATHER, DRIVERS)
    assert list(df["IsPitLap"]) == [False, True, True, False]


def test_missing_lap_duration_becomes_nan():
    assert build()["LapTimeS"].isna().tolist() == [False, False, False, True]


def test_weather_and_driver_attached():
    df = build()
    assert (df["TrackTemp"] == 40.0).all() and (df["Driver"] == "AAA").all()
    assert df["Rainfall"].dtype == float


def test_double_yellow_marks_overlapping_laps_only():
    events = [rc(100, flag="DOUBLE YELLOW", scope="Sector", sector=3),
              rc(120, flag="CLEAR", scope="Sector", sector=3)]
    assert list(build(events)["TrackStatus"]) == ["1", "2", "1", "1"]


def test_safety_car_window_beats_yellow():
    events = [rc(0, flag="YELLOW", scope="Track"),
              rc(95, category="SafetyCar", message="SAFETY CAR DEPLOYED"),
              rc(230, category="SafetyCar", message="SAFETY CAR IN THIS LAP"),
              rc(210, flag="CLEAR", scope="Track")]
    assert list(build(events)["TrackStatus"])[1:3] == ["4", "4"]


def test_track_wide_red_flag_closes_even_though_its_sector_is_missing():
    # Real race-control rows mix numeric sectors with missing ones; pandas then stores the missing
    # ones as NaN, and NaN never equals itself, so a track-wide red flag used to stay open to the
    # end of the race. The first two rows make the sector column numeric, as in real data.
    events = [rc(0, flag="YELLOW", scope="Sector", sector=2),
              rc(10, flag="CLEAR", scope="Sector", sector=2),
              rc(100, flag="RED", scope="Track"),
              rc(120, flag="CLEAR", scope="Track"),
              rc(270, flag="CHEQUERED", scope="Track")]
    assert list(build(events)["TrackStatus"]) == ["2", "5", "1", "1"]


def test_a_red_flag_ends_the_safety_car_that_was_running():
    # No "SAFETY CAR IN THIS LAP" follows a red flag. The safety car must end at the red flag, not
    # stay open to the end of the race (the chequered flag at 270 is the last message).
    events = [rc(0, category="SafetyCar", message="SAFETY CAR DEPLOYED"),
              rc(100, flag="RED", scope="Track"),
              rc(130, flag="CLEAR", scope="Track"),
              rc(270, flag="CHEQUERED", scope="Track")]
    assert list(build(events)["TrackStatus"]) == ["4", "5", "1", "1"]


def test_a_red_flag_ends_a_virtual_safety_car_too():
    events = [rc(0, category="SafetyCar", message="VIRTUAL SAFETY CAR DEPLOYED"),
              rc(100, flag="RED", scope="Track"),
              rc(130, flag="CLEAR", scope="Track"),
              rc(270, flag="CHEQUERED", scope="Track")]
    assert list(build(events)["TrackStatus"]) == ["6", "5", "1", "1"]


def test_a_safety_car_after_a_red_flag_is_seen_as_a_new_one():
    events = [rc(0, category="SafetyCar", message="SAFETY CAR DEPLOYED"),
              rc(40, flag="RED", scope="Track"),
              rc(60, flag="CLEAR", scope="Track"),
              rc(200, category="SafetyCar", message="SAFETY CAR DEPLOYED"),
              rc(260, category="SafetyCar", message="SAFETY CAR IN THIS LAP")]
    assert list(build(events)["TrackStatus"]) == ["5", "1", "4", "1"]


def test_virtual_safety_car_escalating_to_safety_car():
    # Message order mirrors what OpenF1 returned for a real race (VSC, then SC, then "IN THIS LAP").
    events = [rc(95, category="SafetyCar", message="VIRTUAL SAFETY CAR DEPLOYED"),
              rc(185, category="SafetyCar", message="SAFETY CAR DEPLOYED"),
              rc(230, category="SafetyCar", message="SAFETY CAR IN THIS LAP")]
    assert list(build(events)["TrackStatus"]) == ["1", "6", "4", "1"]


def test_lap_without_start_time_is_kept_with_unknown_status():
    laps = [*LAPS, {"driver_number": 1, "lap_number": 5, "date_start": None, "lap_duration": 90.0,
                    "is_pit_out_lap": False}]
    stints = [*STINTS[:1], {**STINTS[1], "lap_end": 5}]
    df = build_lap_table(RACE, laps, stints, PITS, [], WEATHER, DRIVERS)
    last = df[df["LapNumber"] == 5].iloc[0]
    assert last["TrackStatus"] == "?" and pd.isna(last["TrackTemp"])


def test_no_laps_raises():
    with pytest.raises(OpenF1Error):
        build_lap_table(RACE, [], [], [], [], [], [])


def make_client(handler, tmp_path, sleeps):
    http = httpx.Client(base_url="https://api.test/v1", transport=httpx.MockTransport(handler))
    return OpenF1Client(cache_dir=tmp_path, min_interval_s=1.0, client=http,
                        sleep=sleeps.append, clock=lambda: 0.0)


def test_client_caches_responses(tmp_path):
    calls = []

    def handler(req):
        calls.append(req.url)
        return httpx.Response(200, json=[{"a": 1}])

    client = make_client(handler, tmp_path, [])
    assert client.get("laps", session_key=1) == [{"a": 1}]
    assert client.get("laps", session_key=1) == [{"a": 1}]
    assert len(calls) == 1


def test_client_backs_off_on_429_then_succeeds(tmp_path):
    answers = iter([httpx.Response(429, headers={"Retry-After": "3"}), httpx.Response(200, json=[])])
    sleeps = []
    client = make_client(lambda req: next(answers), tmp_path, sleeps)
    assert client.get("laps", session_key=2) == []
    assert 3.0 in sleeps


def test_client_treats_no_results_404_as_empty(tmp_path):
    resp = httpx.Response(404, json={"detail": "No results found."})
    assert make_client(lambda req: resp, tmp_path, []).get("pit", session_key=4) == []


def test_client_raises_on_404(tmp_path):
    client = make_client(lambda req: httpx.Response(404), tmp_path, [])
    with pytest.raises(OpenF1Error):
        client.get("laps", session_key=3)


def test_source_skips_cancelled_meetings(tmp_path):
    def handler(req):
        ep = req.url.path.rsplit("/", 1)[1]
        data = {
            "meetings": [{"meeting_key": 1, "is_cancelled": True},
                         {"meeting_key": 2, "is_cancelled": False}],
            "sessions": [{"session_key": 99}],
            "laps": LAPS, "stints": STINTS, "pit": PITS, "race_control": [], "weather": WEATHER,
            "drivers": DRIVERS,
        }[ep]
        return httpx.Response(200, json=data)

    source = OpenF1Source(make_client(handler, tmp_path, []))
    assert len(source.load_race_laps(RACE)) == 4

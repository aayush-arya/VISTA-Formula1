"""Jolpica adapter tests. Fixtures are HAND-WRITTEN, Ergast-shaped examples, not real results."""
import httpx
import pandas as pd
import pytest

from vista.data.jolpica import JolpicaClient, JolpicaError, JolpicaSource, parse_results
from vista.data.schema import RaceRef
from vista.data.validation import compare_laps_to_results

RACE = RaceRef(2023, "Test Grand Prix")

RACES = {"MRData": {"RaceTable": {"Races": [
    {"round": "1", "raceName": "Other Grand Prix"},
    {"round": "2", "raceName": "Test Grand Prix"},
]}}}
RESULTS = {"MRData": {"RaceTable": {"Races": [{"Results": [
    {"number": "1", "position": "1", "points": "25", "grid": "2", "laps": "50", "status": "Finished",
     "Driver": {"code": "AAA"}, "Constructor": {"name": "Team A"}},
    {"number": "2", "position": "2", "points": "18", "grid": "1", "laps": "49", "status": "+1 Lap",
     "Driver": {"code": "BBB"}, "Constructor": {"name": "Team B"}},
]}]}}}


def make_client(handler, tmp_path, sleeps, clock=lambda: 0.0, **kw):
    http = httpx.Client(base_url="https://api.test/ergast/f1", transport=httpx.MockTransport(handler))
    return JolpicaClient(cache_dir=tmp_path, client=http, sleep=sleeps.append, clock=clock, **kw)


def test_parse_results_types_and_columns():
    df = parse_results(RACE, 2, RESULTS["MRData"])
    assert list(df["Driver"]) == ["AAA", "BBB"]
    assert df["FinalPosition"].tolist() == [1, 2] and df["Points"].tolist() == [25.0, 18.0]
    assert df["RaceId"].unique().tolist() == ["2023_Test_Grand_Prix"]


def test_source_resolves_round_then_fetches_results(tmp_path):
    seen = []

    def handler(req):
        seen.append(req.url.path)
        return httpx.Response(200, json=RACES if req.url.path.endswith("races.json") else RESULTS)

    df = JolpicaSource(make_client(handler, tmp_path, [])).race_results(RACE)
    assert seen == ["/ergast/f1/2023/races.json", "/ergast/f1/2023/2/results.json"]
    assert len(df) == 2 and (df["Round"] == 2).all()


def test_unknown_race_name_raises(tmp_path):
    client = make_client(lambda req: httpx.Response(200, json=RACES), tmp_path, [])
    with pytest.raises(JolpicaError):
        JolpicaSource(client).round_number(RaceRef(2023, "Nope Grand Prix"))


def test_429_honours_retry_after(tmp_path):
    answers = iter([httpx.Response(429, headers={"Retry-After": "7"}), httpx.Response(200, json=RACES)])
    sleeps = []
    client = make_client(lambda req: next(answers), tmp_path, sleeps)
    assert client.table("/2023/races.json", limit=100) == RACES["MRData"]
    assert 7.0 in sleeps


def test_hourly_budget_makes_client_wait_for_the_window(tmp_path):
    now = [0.0]
    sleeps = []

    def fake_sleep(s):
        sleeps.append(s)
        now[0] += s

    http = httpx.Client(base_url="https://api.test/ergast/f1",
                        transport=httpx.MockTransport(lambda req: httpx.Response(200, json=RACES)))
    client = JolpicaClient(cache_dir=tmp_path, client=http, sleep=fake_sleep, clock=lambda: now[0],
                           min_interval_s=0.0, hourly_budget=2)
    for i in range(3):
        client.table("/x.json", n=i)  # different params, so no cache hits
    assert max(sleeps) >= 3599.0  # third request had to wait for the first to leave the hour window


def test_compare_laps_to_results_reports_gaps():
    laps = pd.DataFrame({"DriverNumber": [1] * 50 + [2] * 47, "LapNumber": list(range(1, 51)) + list(range(1, 48)),
                         "LapTimeS": [90.0] * 97})
    results = parse_results(RACE, 2, RESULTS["MRData"])
    cmp = compare_laps_to_results(laps, results).set_index("DriverNumber")
    assert cmp.loc[1, "lap_gap"] == 0 and cmp.loc[2, "lap_gap"] == -2

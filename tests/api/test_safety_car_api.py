"""POST /predict/safety-car and the service that fits its model. HAND-WRITTEN and SYNTHETIC data
only; no network."""
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from vista_api.copilot_service import fit_safety_car
from vista_api.deps import get_copilot_tools, get_repo, get_settings
from vista_api.main import app
from vista_api.repository import DemoRepository
from vista_api.settings import ROOT, Settings

from vista.copilot.tools import ToolContext, build_registry
from vista.data.track_events import lap_flags
from vista.models.safety_car import fit_hazard

RACE = "2099_Demo_Grand_Prix"
DEMO = Settings("demo", ROOT / "demo_bundle", ROOT / "data" / "none", ROOT / "footage_none")


def table(onsets: set[int], n: int = 30) -> pd.DataFrame:
    rows = [(lap, lap / n, lap == 1, lap in onsets, lap in onsets) for lap in range(1, n + 1)]
    return pd.DataFrame(rows, columns=["lap", "progress", "first_lap", "yellow_prev", "onset"])


@pytest.fixture
def demo_client():
    app.dependency_overrides[get_settings] = lambda: DEMO
    app.dependency_overrides[get_repo] = lambda: DemoRepository(DEMO.demo_dir)
    app.dependency_overrides.pop(get_copilot_tools, None)
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def model_client():
    """The demo race, with a hand-built model that has seen enough safety cars."""
    repo = DemoRepository(DEMO.demo_dir)
    model = fit_hazard([table({5, 10, 15, 20, 25}), table({6, 11, 16, 21, 26})], ["progress"], ["a", "b"])
    reg = build_registry(
        ToolContext(laps_for=repo.get_laps, safety_car=model, is_demo=True), safety_car=True
    )
    app.dependency_overrides[get_settings] = lambda: DEMO
    app.dependency_overrides[get_repo] = lambda: repo
    app.dependency_overrides[get_copilot_tools] = lambda: reg
    yield TestClient(app), repo, model
    app.dependency_overrides.clear()


def _lap_where(repo, running: bool) -> int:
    flags = lap_flags(repo.get_laps(RACE))
    neutral = flags["safety_car"] | flags["red_flag"]
    return int(flags.index[neutral == running][0])


def test_the_demo_bundle_has_too_few_safety_cars_for_a_model_so_the_endpoint_says_503(demo_client):
    res = demo_client.post("/predict/safety-car", json={"race_id": RACE, "lap": 5})
    assert res.status_code == 503 and "no safety-car model" in res.json()["detail"]


def test_a_prediction_is_labelled_as_a_rough_prior_and_matches_the_model(model_client):
    client, repo, model = model_client
    lap = _lap_where(repo, running=False)
    res = client.post("/predict/safety-car", json={"race_id": RACE, "lap": lap, "laps_ahead": 5})
    assert res.status_code == 200
    body = res.json()
    total = int(repo.get_laps(RACE)["LapNumber"].max())
    assert body["laps_ahead"] == 5 and body["safety_car_running"] is False and body["is_demo"] is True
    yellow = body["yellow_flag_this_lap"]
    expected = round(100 * model.onset_probability(lap + 1, (lap + 1) / total, yellow), 1)
    assert body["chance_next_lap_percent"] == expected
    assert "not a forecast" in body["caveat"].lower()
    assert body["n_training_races"] == 2 and body["safety_car_starts_seen"] == model.n_events


def test_while_a_safety_car_runs_there_is_no_chance_and_no_made_up_duration(model_client):
    client, repo, _ = model_client
    body = client.post("/predict/safety-car", json={"race_id": RACE, "lap": _lap_where(repo, True)}).json()
    assert body["safety_car_running"] is True and body["chance_next_lap_percent"] is None
    assert "how long" in body["note"]


@pytest.mark.parametrize(
    ("over", "status"),
    [({"race_id": "nope"}, 404), ({"lap": 9999}, 422), ({"lap": 0}, 422), ({"laps_ahead": 21}, 422)],
)
def test_bad_requests_get_clear_errors(model_client, over, status):
    client, _, _ = model_client
    res = client.post("/predict/safety-car", json={"race_id": RACE, "lap": 5} | over)
    assert res.status_code == status and res.json()["detail"]


def _write(folder, name: str, sc_laps: set[int], total: int = 30):
    folder.mkdir(parents=True, exist_ok=True)
    rows = [
        {"Driver": d, "LapNumber": n, "TrackStatus": "4" if n in sc_laps else "1"}
        for d in ("AAA", "BBB")
        for n in range(1, total + 1)
    ]
    pd.DataFrame(rows).to_parquet(folder / f"{name}.parquet")


def _local(tmp_path):
    return Settings(
        "local", ROOT / "demo_bundle", tmp_path / "laps", ROOT / "footage_none",
        safety_car_laps_dir=tmp_path / "sc",
    )


def test_the_model_is_fitted_on_both_folders_and_never_on_the_held_out_race(tmp_path):
    for i in range(3):
        _write(tmp_path / "laps", f"dev{i}", {8, 9})
    for i in range(3):
        _write(tmp_path / "sc", f"extra{i}", {14, 15})
    _write(tmp_path / "laps", "heldout", {20})
    model = fit_safety_car(DemoRepository(DEMO.demo_dir), _local(tmp_path), "heldout")
    assert model is not None
    assert "heldout" not in model.trained_on
    assert model.trained_on == sorted(["dev0", "dev1", "dev2", "extra0", "extra1", "extra2"])
    assert model.n_later_events == 6


def test_with_too_few_safety_cars_no_model_is_offered(tmp_path):
    for i in range(3):
        _write(tmp_path / "laps", f"quiet{i}", set())
    _write(tmp_path / "sc", "one", {10})
    assert fit_safety_car(DemoRepository(DEMO.demo_dir), _local(tmp_path), None) is None


def test_the_same_race_in_two_folders_is_a_loud_error_not_a_silent_no_model(tmp_path):
    _write(tmp_path / "laps", "twice", {10})
    _write(tmp_path / "sc", "twice", {10})
    with pytest.raises(ValueError, match="more than one folder"):
        fit_safety_car(DemoRepository(DEMO.demo_dir), _local(tmp_path), None)

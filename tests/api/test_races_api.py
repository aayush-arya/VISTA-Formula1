"""API tests against the committed SYNTHETIC demo bundle (never real race data)."""
import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from vista_api.deps import get_repo, get_settings
from vista_api.main import app
from vista_api.repository import DemoRepository, LocalRepository
from vista_api.settings import ROOT, Settings

RACE = "2099_Demo_Grand_Prix"
BUNDLE_DIR = ROOT / "demo_bundle"


@pytest.fixture
def client():
    settings = Settings("demo", ROOT / "demo_bundle", ROOT / "data" / "none", ROOT / "footage_none")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_repo] = lambda: DemoRepository(settings.demo_dir)
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_reports_demo_mode(client):
    body = client.get("/health").json()
    assert body["is_demo"] is True and body["data_mode"] == "demo"


def test_races_are_labelled_synthetic(client):
    races = client.get("/races").json()
    assert len(races) == 1
    assert races[0]["is_demo"] is True and races[0]["source"] == "synthetic"
    assert races[0]["clips"][0]["id"] == "demo-clip-1"


def test_laps_for_race_and_driver(client):
    laps = client.get(f"/races/{RACE}/laps").json()
    assert len(laps) == 8 * 30
    one = client.get(f"/races/{RACE}/laps", params={"driver": "ALP"}).json()
    assert len(one) == 30 and {x["driver"] for x in one} == {"ALP"}


def test_state_orders_drivers_and_flags_safety_car(client):
    s = client.get(f"/races/{RACE}/state", params={"lap": 15, "driver": "BRV"}).json()
    assert s["flag"] == "SC" and s["is_demo"] is True
    assert [d["position"] for d in s["drivers"]] == list(range(1, 9))
    assert s["drivers"][0]["gap_to_leader_s"] == 0 and s["focus"]["driver"] == "BRV"


def test_unknown_race_lap_and_driver_return_404(client):
    assert client.get("/races/nope/laps").status_code == 404
    assert client.get(f"/races/{RACE}/state", params={"lap": 99}).status_code == 404
    assert client.get(f"/races/{RACE}/state", params={"lap": 5, "driver": "ZZZ"}).status_code == 404
    assert client.get(f"/races/{RACE}/state", params={"lap": 0}).status_code == 422


def test_overlay_and_validation(client):
    clip = client.get("/video/demo-clip-1/overlay").json()
    assert clip["is_demo"] is True and len(clip["frames"]) == 120 and len(clip["frames"][0]["boxes"]) == 6
    assert client.get("/video/missing/overlay").status_code == 404
    assert client.get("/video/bad.id/overlay").status_code == 422


def test_stream_serves_only_local_footage(client, tmp_path):
    assert client.get("/video/demo-clip-1/stream").status_code == 404
    (tmp_path / "demo-clip-1.mp4").write_bytes(b"not a real video")
    settings = Settings("demo", ROOT / "demo_bundle", ROOT / "data" / "none", tmp_path)
    app.dependency_overrides[get_settings] = lambda: settings
    assert client.get("/video/demo-clip-1/stream").content == b"not a real video"
    assert client.get("/video/..%2Fsecret/stream").status_code in (404, 422)


def test_local_repository_reads_parquet(tmp_path):
    df = pd.DataFrame({
        "Year": [2023] * 4, "Event": ["Test Grand Prix"] * 4, "Driver": ["AAA", "AAA", "BBB", "BBB"],
        "DriverNumber": [1, 1, 2, 2], "LapNumber": [1, 2, 1, 2], "LapTimeS": [90.0, 91.0, 92.0, 93.0],
        "Compound": ["SOFT"] * 4, "TyreLife": [0, 1, 0, 1], "IsPitLap": [False] * 4, "TrackStatus": ["1"] * 4,
    })
    df.to_parquet(tmp_path / "2023_Test_Grand_Prix.parquet", index=False)
    repo = LocalRepository(tmp_path)
    race = repo.list_races()[0]
    assert race.id == "2023_Test_Grand_Prix" and race.is_demo is False and race.drivers == 2
    assert len(repo.get_laps(race.id)) == 4


def test_data_sources_registry_states_footage_is_never_redistributed(client):
    sources = {s["id"]: s for s in client.get("/data/sources").json()}
    assert {"openf1", "jolpica", "fastf1", "fia", "footage", "demo"} <= set(sources)
    assert sources["footage"]["redistribution"] == "never"
    assert sources["demo"]["redistribution"] == "yes"
    assert all(s["licence"] and s["access"] for s in sources.values())


def test_models_registry_has_baseline_numbers_and_planned_models_without_metrics(client):
    models = {m["id"]: m for m in client.get("/models").json()}
    baseline = models["tyre-baseline"]
    assert baseline["status"] == "baseline" and baseline["evidence"] == "EXP-005"
    assert {m["label"] for m in baseline["metrics"]} == {"Constant", "Linear", "Gradient boosting"}
    planned = [m for m in models.values() if m["status"] == "planned"]
    assert planned and all(m["metrics"] == [] for m in planned)


def test_eval_runs_in_demo_mode_is_one_labelled_synthetic_run(client):
    runs = client.get("/eval/runs").json()
    assert len(runs) == 1 and runs[0]["is_demo"] is True
    assert "SYNTHETIC" in runs[0]["title"]
    for row in runs[0]["rows"]:
        assert row["ci_low"] <= row["error_rate"] <= row["ci_high"]
    by_cfg: dict[str, float] = {}
    for e in runs[0]["error_analysis"]:
        by_cfg[e["config"]] = by_cfg.get(e["config"], 0.0) + e["share"]
    assert by_cfg and all(abs(v - 1.0) < 0.01 for v in by_cfg.values())


def test_eval_runs_is_empty_for_local_data_without_saved_runs(tmp_path):
    assert LocalRepository(tmp_path).list_eval_runs() == []
    assert LocalRepository(tmp_path, tmp_path / "missing").list_eval_runs() == []


def test_local_mode_serves_saved_runs_and_skips_bad_files(tmp_path):
    run = json.loads(next((BUNDLE_DIR / "eval").glob("*.json")).read_text(encoding="utf-8"))
    (tmp_path / "dev.json").write_text(json.dumps(run), encoding="utf-8")
    (tmp_path / "broken.json").write_text("{not json", encoding="utf-8")
    (tmp_path / "wrong.json").write_text(json.dumps({"id": "x"}), encoding="utf-8")
    (tmp_path / "dev.questions.jsonl").write_text("{}\n", encoding="utf-8")
    runs = LocalRepository(tmp_path / "laps", tmp_path).list_eval_runs()
    assert [r.id for r in runs] == [run["id"]]

"""Local-footage API tests. The 'videos' are placeholder bytes in a temp folder, never real footage."""
import json

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from vista_api.deps import get_repo
from vista_api.main import app
from vista_api.repository import DemoRepository, LocalRepository
from vista_api.settings import ROOT

RACE = "2023_Test_Grand_Prix"
BYTES = b"PLACEHOLDER BYTES, NOT A VIDEO, 0123456789"


def clip(id: str, **extra):
    return {"id": id, "race_id": RACE, "title": f"Clip {id}", "file": f"{id}.mp4",
            "start_lap": 1, "end_lap": 2} | extra


@pytest.fixture
def setup(tmp_path):
    laps, footage = tmp_path / "laps", tmp_path / "footage"
    laps.mkdir()
    footage.mkdir()
    pd.DataFrame({
        "Year": [2023] * 2, "Event": ["Test Grand Prix"] * 2, "Driver": ["AAA", "AAA"],
        "DriverNumber": [1, 1], "LapNumber": [1, 2], "LapTimeS": [90.0, 91.0],
        "Compound": ["SOFT"] * 2, "TyreLife": [0, 1], "IsPitLap": [False] * 2, "TrackStatus": ["1"] * 2,
    }).to_parquet(laps / f"{RACE}.parquet", index=False)
    (footage / "here.mp4").write_bytes(BYTES)
    manifest = {"clips": [
        clip("here", lap_starts_s=[0.0, 40.0], duration_s=80.0),
        clip("gone"),  # listed, but its file was never copied in
        clip("other", race_id="2023_Another_Grand_Prix"),
    ]}
    (footage / "other.mp4").write_bytes(BYTES)
    (footage / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    repo = LocalRepository(laps, None, footage)
    app.dependency_overrides[get_repo] = lambda: repo
    yield TestClient(app), footage
    app.dependency_overrides.clear()


def test_only_clips_with_a_file_for_that_race_are_listed(setup):
    client, _ = setup
    [race] = client.get("/races").json()
    [c] = race["clips"]
    assert c["id"] == "here" and c["has_video"] is True
    assert c["lap_starts_s"] == [0.0, 40.0] and c["duration_s"] == 80.0


def test_an_unknown_duration_is_reported_as_zero(setup):
    client, footage = setup
    (footage / "manifest.json").write_text(json.dumps({"clips": [clip("here")]}), encoding="utf-8")
    [c] = client.get("/races").json()[0]["clips"]
    assert c["duration_s"] == 0.0 and c["lap_starts_s"] is None


def test_stream_serves_the_listed_file_with_its_media_type(setup):
    client, _ = setup
    res = client.get("/video/here/stream")
    assert res.status_code == 200 and res.content == BYTES
    assert res.headers["content-type"] == "video/mp4"


def test_stream_supports_range_requests_so_seeking_works(setup):
    client, _ = setup
    res = client.get("/video/here/stream", headers={"Range": "bytes=4-11"})
    assert res.status_code == 206 and res.content == BYTES[4:12]
    assert res.headers["content-range"] == f"bytes 4-11/{len(BYTES)}"


def test_stream_refuses_anything_not_in_the_manifest(setup):
    client, footage = setup
    (footage / "unlisted.mp4").write_bytes(BYTES)
    assert client.get("/video/unlisted/stream").status_code == 404  # present, but not listed
    assert client.get("/video/gone/stream").status_code == 404  # listed, but no file
    assert client.get("/video/nope/stream").status_code == 404
    assert client.get("/video/..%2Fmanifest/stream").status_code in (404, 422)


def test_overlay_comes_from_the_perception_output_folder(setup):
    client, footage = setup
    assert client.get("/video/here/overlay").status_code == 404  # perception has not run
    (footage / "overlay").mkdir()
    overlay = {
        "clip_id": "here", "fps": 5, "is_demo": False, "note": "Detections from the local clip.",
        "frames": [{"t": 0.0, "lap": 1, "flag": "GREEN", "boxes": []}],
    }
    (footage / "overlay" / "here.json").write_text(json.dumps(overlay), encoding="utf-8")
    body = client.get("/video/here/overlay").json()
    assert body["is_demo"] is False and body["frames"][0]["lap"] == 1


def test_demo_mode_never_serves_real_footage_even_if_a_file_matches(tmp_path):
    (tmp_path / "demo-clip-1.mp4").write_bytes(BYTES)
    app.dependency_overrides[get_repo] = lambda: DemoRepository(ROOT / "demo_bundle")
    try:
        assert TestClient(app).get("/video/demo-clip-1/stream").status_code == 404
    finally:
        app.dependency_overrides.clear()

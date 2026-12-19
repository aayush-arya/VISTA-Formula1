"""POST /predict/degradation over the committed SYNTHETIC demo bundle. No network."""
import pytest
from fastapi.testclient import TestClient
from vista_api.deps import get_copilot_tools, get_repo, get_settings
from vista_api.main import app
from vista_api.repository import DemoRepository
from vista_api.settings import ROOT, Settings

from vista.copilot.tools import ToolContext, build_registry

RACE = "2099_Demo_Grand_Prix"
BODY = {"race_id": RACE, "driver": "BRV", "lap": 10}


@pytest.fixture
def client():
    settings = Settings("demo", ROOT / "demo_bundle", ROOT / "data" / "none", ROOT / "footage_none")
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_repo] = lambda: DemoRepository(settings.demo_dir)
    app.dependency_overrides.pop(get_copilot_tools, None)
    yield TestClient(app)
    app.dependency_overrides.clear()


def post(client, **over):
    return client.post("/predict/degradation", json=BODY | over)


def test_a_prediction_is_labelled_as_a_synthetic_development_baseline(client):
    res = post(client)
    assert res.status_code == 200
    body = res.json()
    assert body["is_demo"] is True and body["driver"] == "BRV" and body["laps_ahead"] == 0
    assert isinstance(body["predicted_delta_s"], float)
    assert "development baseline" in body["model"].lower()
    assert "not a validated" in body["caveat"].lower()
    assert body["trained_on"] == [RACE] and body["n_training_laps"] > 0


def test_laps_ahead_moves_the_tyre_age_forward(client):
    now, later = post(client).json(), post(client, laps_ahead=5).json()
    assert later["tyre_life_at_prediction"] == now["tyre_life_at_prediction"] + 5
    assert later["compound"] == now["compound"]


def test_the_endpoint_and_the_copilot_tool_give_the_same_number(client):
    settings = Settings("demo", ROOT / "demo_bundle", ROOT / "data" / "none", ROOT / "footage_none")
    tools = get_copilot_tools(DemoRepository(settings.demo_dir), settings)  # what the copilot uses
    tool = tools.call("predict_degradation", BODY | {"laps_ahead": 3})
    assert tool.ok
    assert post(client, laps_ahead=3).json()["predicted_delta_s"] == tool.data["predicted_delta_s"]


@pytest.mark.parametrize("over", [{"race_id": "nope"}, {"driver": "ZZZ"}, {"lap": 999}])
def test_unknown_race_driver_or_lap_is_404(client, over):
    res = post(client, **over)
    assert res.status_code == 404 and res.json()["detail"]


@pytest.mark.parametrize("over", [{"lap": 0}, {"laps_ahead": 21}, {"laps_ahead": -1}, {"driver": 5}])
def test_invalid_requests_are_422(client, over):
    assert post(client, **over).status_code == 422


def test_no_fitted_model_is_503_not_a_server_error(client):
    import pandas as pd

    ctx = ToolContext(laps_for=lambda _: pd.DataFrame(), degradation=None)
    app.dependency_overrides[get_copilot_tools] = lambda: build_registry(ctx)
    res = post(client)
    assert res.status_code == 503 and "no degradation model" in res.json()["detail"]


def test_the_endpoint_is_documented(client):
    spec = client.get("/openapi.json").json()
    op = spec["paths"]["/predict/degradation"]["post"]
    assert "DEVELOPMENT BASELINE" in op["description"]
    assert {"DegradationRequest", "DegradationOut"} <= set(spec["components"]["schemas"])

"""Typed tools over the committed SYNTHETIC demo bundle. No network, no real race data."""
import json
from pathlib import Path

import pandas as pd
import pytest

from vista.copilot.rules import RuleIndex, load_chunks_json
from vista.copilot.tools import ToolContext, build_registry
from vista.models.degradation import fit_degradation

BUNDLE = Path(__file__).resolve().parents[1] / "demo_bundle"
RACE = "2099_Demo_Grand_Prix"


def _laps(race_id: str) -> pd.DataFrame:
    if race_id != RACE:
        raise LookupError(race_id)
    df = pd.DataFrame(json.loads((BUNDLE / "laps" / f"{RACE}.json").read_text(encoding="utf-8")))
    df["RaceId"] = RACE
    return df


@pytest.fixture(scope="module")
def registry():
    ctx = ToolContext(
        laps_for=_laps,
        degradation=fit_degradation(_laps(RACE)),
        rules=RuleIndex(load_chunks_json(BUNDLE / "rules" / "demo_rules.json")),
    )
    return build_registry(ctx)


def test_specs_describe_all_three_tools_with_json_schemas(registry):
    specs = {s.name: s for s in registry.specs()}
    assert set(specs) == {"get_race_state", "predict_degradation", "search_rules"}
    assert specs["get_race_state"].parameters["properties"]["lap"]["minimum"] == 1


def test_race_state_returns_rounded_numbers_and_a_focus_driver(registry):
    res = registry.call("get_race_state", {"race_id": RACE, "lap": 10, "driver": "BRV"})
    assert res.ok and res.data["is_demo"] is True
    assert res.data["focus"]["driver"] == "BRV"
    assert res.data["drivers"][0]["position"] == 1
    gap = res.data["focus"]["gap_to_leader_s"]
    assert gap == round(gap, 3)


def test_predict_degradation_reports_its_training_data(registry):
    res = registry.call("predict_degradation", {"race_id": RACE, "driver": "ALP", "lap": 10})
    assert res.ok
    assert res.data["trained_on"] == [RACE] and res.data["n_training_laps"] > 30
    assert "not a validated" in res.data["caveat"]
    later = registry.call(
        "predict_degradation", {"race_id": RACE, "driver": "ALP", "lap": 10, "laps_ahead": 5}
    )
    assert later.data["tyre_life_at_prediction"] == res.data["tyre_life_at_prediction"] + 5


def test_search_rules_returns_citable_chunk_ids(registry):
    res = registry.call("search_rules", {"query": "overtake behind the safety vehicle"})
    assert res.ok
    assert res.data["chunks"][0]["id"] == "2099:D5.2"
    assert all(c["synthetic"] for c in res.data["chunks"])


@pytest.mark.parametrize(
    ("name", "args", "needle"),
    [
        ("nope", {}, "unknown tool"),
        ("get_race_state", {"race_id": RACE}, "lap"),
        ("get_race_state", {"race_id": RACE, "lap": 0}, "lap"),
        ("get_race_state", {"race_id": "missing", "lap": 1}, "unknown race"),
        ("get_race_state", {"race_id": RACE, "lap": 999}, "no laps"),
        ("get_race_state", {"race_id": RACE, "lap": 3, "driver": "ZZZ"}, "not running"),
        ("predict_degradation", {"race_id": RACE, "driver": "ZZZ", "lap": 3}, "not running"),
        ("search_rules", {"query": "x"}, "query"),
    ],
)
def test_failures_are_returned_as_data_not_raised(registry, name, args, needle):
    res = registry.call(name, args)
    assert not res.ok and needle in (res.error or "")


def test_missing_model_and_rules_are_reported_and_flags_hide_tools():
    bare = build_registry(ToolContext(laps_for=_laps))
    assert not bare.call("predict_degradation", {"race_id": RACE, "driver": "ALP", "lap": 3}).ok
    assert "no regulations" in (bare.call("search_rules", {"query": "pit lane"}).error or "")
    video_only = build_registry(ToolContext(laps_for=_laps), rules=False, predictions=False)
    assert [s.name for s in video_only.specs()] == ["get_race_state"]


def test_state_tool_can_be_switched_off_for_ablations():
    none = build_registry(ToolContext(laps_for=_laps), rules=False, predictions=False, state=False)
    assert none.specs() == []


def test_failures_carry_a_kind_so_callers_can_pick_a_status_code(registry):
    assert registry.call("get_race_state", {"race_id": "nope", "lap": 1}).error_kind == "not_found"
    assert registry.call("get_race_state", {"race_id": RACE, "lap": 0}).error_kind == "invalid"
    assert registry.call("nothing", {}).error_kind is None
    assert registry.call("get_race_state", {"race_id": RACE, "lap": 10}).error_kind is None

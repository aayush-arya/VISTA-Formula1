"""Undercut strategy questions: generation, scoring, the tool and the leave-one-race-out rule.
All data are SYNTHETIC (tests/strategy_helpers.py)."""
from __future__ import annotations

import pandas as pd
import pytest

from strategy_helpers import races
from vista.copilot.tools import ToolContext, build_registry
from vista.data.pit_events import undercut_attempts
from vista.evaluation.ablations import AblationConfig, EvalSettings, load_settings
from vista.evaluation.questions import EvalQuestion, undercut_questions
from vista.evaluation.runner import RunInputs, _Tooling, run_evaluation
from vista.evaluation.scoring import extract_value, score_answer
from vista.models.undercut import FEATURE_SETS, fit_undercut

RACES = races()
TRAIN = {r: undercut_attempts(df, r)[0] for r, df in RACES.items()}
FIRST = next(iter(RACES))


def test_each_attempt_becomes_one_yes_no_question_whose_truth_is_what_happened():
    qs = undercut_questions(RACES[FIRST], seed=1, per_race=8)
    assert len(qs) == 3  # three attempts in a race
    attempts = TRAIN[FIRST]
    assert sorted(q.driver for q in qs) == sorted(attempts["driver"])
    for q in qs:
        a = attempts[attempts["driver"] == q.driver].iloc[0]
        assert q.kind == "undercut" and q.lap == int(a["decision_lap"]) - 1
        assert q.truth == ("YES" if a["success"] else "NO")
        assert "ANSWER" in q.text and q.driver in q.text
        assert not any(w in q.text.lower() for w in ("gap", "tyre", "seconds", "behind by")), "no hints"


def test_questions_are_capped_seeded_and_empty_when_a_race_has_no_attempts():
    a = undercut_questions(RACES[FIRST], seed=1, per_race=2)
    assert len(a) == 2
    assert [q.id for q in a] == [q.id for q in undercut_questions(RACES[FIRST], seed=1, per_race=2)]
    quiet = RACES[FIRST][RACES[FIRST]["Driver"].isin(["D00", "D01", "D02"])]
    assert undercut_questions(quiet, seed=1) == []


@pytest.mark.parametrize(
    ("text", "expected"),
    [("ANSWER: YES", "YES"), ("answer: no", "NO"), ("Yes, it should.\nANSWER: NO", "NO"),
     ("Yes, probably.", "YES"), ("NO", "NO"), ("There is no way to know.", None),
     ("I cannot say. No data.", None), ("", None)],
)
def test_a_yes_or_no_is_only_read_from_the_answer_line_or_the_start_of_a_line(text, expected):
    assert extract_value("undercut", text) == expected


def question(truth: str) -> EvalQuestion:
    return EvalQuestion("r|undercut|19|D03", "r", 19, "D03", "undercut", "q", truth)


def test_scoring_marks_right_wrong_and_the_reason_for_wrong():
    tool = [{"chance_comes_out_ahead_percent": 61.2}]
    assert score_answer(question("YES"), "ANSWER: YES", "answer", tool, "p").correct
    wrong_grounded = score_answer(question("YES"), "ANSWER: NO", "answer", tool, "p")
    assert (wrong_grounded.correct, wrong_grounded.category) == (False, "prediction_error")
    wrong_guess = score_answer(question("YES"), "ANSWER: NO", "answer", [], "p")
    assert wrong_guess.category == "unsupported_claim"
    assert score_answer(question("YES"), "I do not know", "answer", [], "p").category == "no_answer"
    assert score_answer(question("YES"), "ANSWER: YES", "abstained", tool, "p").category == "no_answer"


def ctx(tables: dict[str, pd.DataFrame], race_id: str) -> ToolContext:
    others = {r: t for r, t in tables.items() if r != race_id}
    model = fit_undercut(list(others.values()), FEATURE_SETS["gap+age+progress"], list(others))
    return ToolContext(laps_for=lambda r: RACES[r], undercut=model, is_demo=True)


def call(reg, **args):
    return reg.call("predict_undercut", {"race_id": FIRST, "driver": "D03", "lap": 18} | args)


def test_the_tool_gives_a_chance_from_the_state_at_that_lap_and_names_what_it_used():
    res = call(build_registry(ctx(TRAIN, FIRST), undercut=True))
    assert res.ok, res.error
    d = res.data
    assert d["car_ahead"] == "D02" and 0 <= d["chance_comes_out_ahead_percent"] <= 100
    assert d["more_likely_outcome"] in ("ahead", "behind")
    assert d["race_in_training_data"] is False and d["n_training_races"] == len(RACES) - 1
    assert d["gap_to_car_ahead_s"] == pytest.approx(1.8, abs=0.05) and "caveat" in d


@pytest.mark.parametrize(
    ("args", "fragment"),
    [({"driver": "D00"}, "leading"), ({"driver": "ZZZ"}, "not running"), ({"race_id": "nope"}, "unknown race"),
     ({"lap": 38}, "too late"), ({"lap": 1}, "invalid arguments")],
)
def test_the_tool_refuses_what_the_model_does_not_cover(args, fragment):
    res = call(build_registry(ctx(TRAIN, FIRST), undercut=True), **args)
    assert not res.ok and fragment in (res.error or "")


def test_the_tool_refuses_a_big_gap_a_safety_car_and_a_missing_model():
    reg = build_registry(ctx(TRAIN, FIRST), undercut=True)
    far = call(reg, driver="D07", lap=35)  # D07 is 0.1 s/lap slower than D06: 3.5 s behind on lap 35
    assert not far.ok and "fitted on gaps up to 3" in (far.error or "")
    sc = RACES[FIRST].copy()
    sc.loc[sc["LapNumber"] == 18, "TrackStatus"] = "4"
    c = ctx(TRAIN, FIRST)
    c.laps_for = lambda r: sc
    assert "safety car" in (call(build_registry(c, undercut=True)).error or "")
    none = ToolContext(laps_for=lambda r: RACES[r], undercut=None)
    assert call(build_registry(none, undercut=True)).error_kind == "unavailable"


def test_the_tool_is_opt_in_so_existing_configurations_keep_their_tool_sets():
    names = {s.name for s in build_registry(ctx(TRAIN, FIRST)).specs()}
    assert "predict_undercut" not in names
    assert "predict_undercut" in {s.name for s in build_registry(ctx(TRAIN, FIRST), undercut=True).specs()}


def cfgs() -> tuple[AblationConfig, ...]:
    every = frozenset({"search_rules", "predict_degradation", "predict_undercut", "get_race_state"})
    return (
        AblationConfig("A", "LLM only", frozenset(), False),
        AblationConfig("C", "+ tools", frozenset({"predict_undercut", "predict_degradation"}), True),
        AblationConfig("D", "+ state", every, True),
        AblationConfig("E", "policy", every, False, kind="policy"),
    )


def run(**kw):
    inputs = RunInputs(dict(RACES), list(RACES), None, False, synthetic=True, undercut_training=TRAIN, **kw)
    settings = EvalSettings(kinds=("undercut",), undercut_per_race=8, n_boot=200, ablations=cfgs())
    return run_evaluation(inputs, settings, run_id="t")


def test_the_whole_harness_runs_on_strategy_questions_and_the_policy_reads_the_tool():
    result = run()
    s = result.summary
    assert s["n_questions"] == 3 * len(RACES)
    assert {r["config"] for r in s["rows"]} == {"A", "C", "D", "E"}
    e = [r for r in result.records if r["config"] == "E"]
    assert all(r["tools"] == ["predict_undercut"] for r in e)
    assert all(r["answered"] for r in e)
    assert {r["kind"] for r in result.records} == {"undercut"}


def test_the_tool_never_trains_on_the_race_it_is_asked_about_or_on_the_held_out_race():
    held = "2099_Undercut_GP_00"
    tooling = _Tooling(RunInputs(dict(RACES), list(RACES), held, False, undercut_training=TRAIN))
    for race in RACES:
        fit = tooling.undercut_fit(race)
        assert fit is not None
        assert race not in fit.trained_on and held not in fit.trained_on
    assert len(tooling.undercut_fit("2099_Undercut_GP_05").trained_on) == len(RACES) - 2


def test_in_a_final_run_the_held_out_race_is_asked_about_but_never_trained_on():
    held = "2099_Undercut_GP_00"
    inputs = RunInputs(dict(RACES), [held], held, True, synthetic=True, undercut_training=TRAIN)
    settings = EvalSettings(kinds=("undercut",), n_boot=100, ablations=cfgs())
    result = run_evaluation(inputs, settings, run_id="final")
    assert result.summary["n_questions"] == 3 and held not in _Tooling(inputs).undercut_fit(held).trained_on  # type: ignore[union-attr]


def test_the_offline_reference_answers_with_the_more_common_outcome_of_the_other_races():
    result = run()
    a = [r for r in result.records if r["config"] == "A"]
    assert all(r["tools"] == [] for r in a)
    for r in a:  # the more common outcome among the OTHER races, never the race asked about
        others = [x for k, t in TRAIN.items() if k != r["race_id"] for x in t["success"]]
        assert r["value"] == ("YES" if sum(others) * 2 >= len(others) else "NO")


def test_the_settings_file_can_pick_the_kinds_and_the_cap(tmp_path):
    f = tmp_path / "e.yaml"
    f.write_text("kinds: [undercut]\nundercut_per_race: 3\nablations:\n  - {key: A, label: a, tools: []}\n", encoding="utf-8")
    s = load_settings(f)
    assert s.kinds == ("undercut",) and s.undercut_per_race == 3
    plain = tmp_path / "plain.yaml"
    plain.write_text("ablations:\n  - {key: A, label: a, tools: []}\n", encoding="utf-8")
    assert load_settings(plain).kinds is None  # the existing configurations are unchanged

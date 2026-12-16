"""Runner: split guards, leave-one-race-out training, ablation behaviour and statistics.

All lap tables are SYNTHETIC and the providers are offline stand-ins, so these tests check the
machinery. They say nothing about any language model.
"""
import json
from pathlib import Path

import pytest

from eval_helpers import pool
from vista.copilot.rules import RuleIndex, load_chunks_json
from vista.evaluation.ablations import AblationConfig, EvalSettings, load_settings
from vista.evaluation.questions import load_rule_questions
from vista.evaluation.runner import (
    HoldoutError,
    RunInputs,
    _Tooling,
    check_split,
    run_evaluation,
)

BUNDLE = Path(__file__).resolve().parents[1] / "demo_bundle"
SETTINGS = EvalSettings(per_kind=6, n_boot=200)


@pytest.fixture(scope="module")
def result():
    laps = pool(3)
    races = list(laps)
    rules = RuleIndex(load_chunks_json(BUNDLE / "rules" / "demo_rules.json"))
    rqs = load_rule_questions(BUNDLE / "rules" / "demo_questions.json", race_id=races[0])
    inputs = RunInputs(laps, races[:2], holdout=races[2], rules=rules, rule_questions=rqs, synthetic=True)
    return run_evaluation(inputs, SETTINGS, run_id="test")


def test_holdout_is_refused_outside_a_final_run():
    with pytest.raises(HoldoutError):
        check_split(["a", "b"], "b", final=False)
    check_split(["a"], "b", final=False)


def test_final_run_must_be_exactly_the_holdout():
    check_split(["b"], "b", final=True)
    with pytest.raises(HoldoutError):
        check_split(["a", "b"], "b", final=True)
    with pytest.raises(HoldoutError):
        check_split(["a"], "b", final=True)
    with pytest.raises(HoldoutError):
        check_split(["a"], None, final=True)


def test_run_evaluation_refuses_the_holdout_race():
    laps = pool(2)
    races = list(laps)
    with pytest.raises(HoldoutError):
        run_evaluation(RunInputs(laps, races, holdout=races[1]), SETTINGS)


def test_degradation_training_never_includes_the_evaluated_or_held_out_race():
    laps = pool(4)
    a, b, c, hold = list(laps)
    tooling = _Tooling(RunInputs(laps, [a], holdout=hold))
    assert tooling.pool(a) == [b, c]
    fit = tooling.fit(a)
    assert fit is not None and sorted(fit.trained_on) == [b, c]
    assert hold not in tooling.fit(b).trained_on  # type: ignore[union-attr]


def test_final_run_trains_on_all_development_races_only():
    laps = pool(3)
    a, b, hold = list(laps)
    tooling = _Tooling(RunInputs(laps, [hold], holdout=hold, final=True))
    assert sorted(tooling.fit(hold).trained_on) == [a, b]  # type: ignore[union-attr]


def test_one_race_has_no_degradation_pool_so_those_questions_are_skipped():
    laps = pool(1)
    res = run_evaluation(RunInputs(laps, list(laps)), SETTINGS)
    assert res.summary["skipped_kinds"] == ["degradation"]
    assert "degradation" not in {r["kind"] for r in res.records}


def test_every_config_answers_the_same_questions(result):
    by_cfg = {}
    for r in result.records:
        by_cfg.setdefault(r["config"], []).append(r["id"])
    assert sorted(by_cfg) == ["A", "B", "C", "D", "E"]
    assert all(ids == by_cfg["A"] for ids in by_cfg.values())
    assert result.summary["n_questions"] == len(by_cfg["A"])


def test_rows_have_intervals_provider_labels_and_paired_differences(result):
    rows = {r["config"]: r for r in result.summary["rows"]}
    for r in rows.values():
        assert 0 <= r["ci_low"] <= r["error_rate"] <= r["ci_high"] <= 1
    assert "diff_vs_ref" not in rows["A"]
    assert all({"diff_vs_ref", "diff_lo", "diff_hi"} <= rows[k].keys() for k in "BCDE")
    assert rows["A"]["provider"] == "prior-only-reference" and rows["E"]["provider"] == "rule-based-policy"
    assert rows["B"]["provider"] == "mock-rule-based"
    assert all(r["is_mock"] for r in rows.values())  # no real model was used


def test_the_run_is_labelled_synthetic_and_not_a_model_comparison(result):
    s = result.summary
    assert s["is_demo"] and s["note"].startswith("SYNTHETIC")
    assert "say nothing about any language model" in s["note"]
    assert s["holdout_used"] is False and len(s["races"]) == 2


def test_more_grounding_means_fewer_errors_on_the_pipeline_check(result):
    rows = {r["config"]: r for r in result.summary["rows"]}
    assert rows["D"]["error_rate"] < rows["B"]["error_rate"] < 1.0
    assert rows["E"]["error_rate"] <= rows["D"]["error_rate"] + 0.05
    assert rows["D"]["diff_hi"] < 0  # D is clearly better than the prior-only reference


def test_policy_reads_state_correctly_so_only_prediction_questions_can_fail(result):
    wrong = [r for r in result.records if r["config"] == "E" and not r["correct"]]
    assert {r["kind"] for r in wrong} <= {"degradation"}


def test_ablated_tools_show_up_as_no_answer_not_as_guesses(result):
    b_state = [r for r in result.records if r["config"] == "B" and r["kind"] == "position"]
    assert b_state and all(r["category"] == "no_answer" and r["tools"] == [] for r in b_state)
    d_state = [r for r in result.records if r["config"] == "D" and r["kind"] == "position"]
    assert all(r["correct"] for r in d_state)


def test_rule_questions_are_answered_from_retrieved_clauses(result):
    d_rules = [r for r in result.records if r["config"] == "D" and r["kind"] == "rule"]
    assert d_rules and sum(r["correct"] for r in d_rules) >= len(d_rules) // 2
    assert all(r["tools"].count("search_rules") <= 1 for r in d_rules)
    # The keyword mock misses questions without a trigger word; that must show as an error,
    # not be hidden by tuning the stand-in to the question set.
    missed = [r for r in d_rules if "search_rules" not in r["tools"]]
    assert all(r["category"] in ("no_answer", "rule_not_cited") for r in missed)


def test_error_shares_failures_and_by_kind_are_consistent(result):
    s = result.summary
    for cfg in "ABCDE":
        shares = [e for e in s["error_analysis"] if e["config"] == cfg]
        if shares:
            assert sum(e["share"] for e in shares) == pytest.approx(1.0, abs=0.01)
    assert all({"question", "expected", "answer", "category"} <= f.keys() for f in s["failures"])
    assert {k["kind"] for k in s["by_kind"]} >= {"position", "degradation", "rule"}
    json.dumps(s)  # the summary must be JSON-serialisable for the API


def test_runs_are_deterministic():
    laps = pool(3)
    races = list(laps)
    inputs = RunInputs(laps, races[:2], holdout=races[2])
    a = run_evaluation(inputs, SETTINGS).summary["rows"]
    b = run_evaluation(inputs, SETTINGS).summary["rows"]
    assert a == b


def test_unknown_tool_names_and_duplicate_keys_are_rejected(tmp_path):
    with pytest.raises(ValueError):
        AblationConfig("Z", "bad", frozenset({"launch_rocket"}), True)
    f = tmp_path / "e.yaml"
    f.write_text("ablations:\n  - {key: A, label: x}\n  - {key: A, label: y}\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_settings(f)

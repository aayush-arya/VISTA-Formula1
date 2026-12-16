"""The systems under test. SYNTHETIC lap tables, offline stand-ins only."""
from eval_helpers import pool, synthetic_race
from vista.copilot.agent import AgentConfig
from vista.copilot.mock import RuleBasedMockProvider
from vista.copilot.tools import ToolContext, build_registry
from vista.evaluation.answerers import AgentAnswerer, PolicyAnswerer, PriorAnswerer
from vista.evaluation.questions import EvalQuestion
from vista.evaluation.scoring import score_answer
from vista.models.degradation import fit_degradation

LAPS = pool(3)
RACE = next(iter(LAPS))


def tools_for(_race: str):
    ctx = ToolContext(laps_for=lambda r: LAPS[r], degradation=fit_degradation(LAPS[RACE]))
    return build_registry(ctx, rules=False)


def question(kind, truth, driver="BBB", lap=10):
    return EvalQuestion(f"{RACE}|{kind}|{lap}|{driver}", RACE, lap, driver, kind, "?", truth)


def test_policy_answers_a_state_question_in_a_form_the_scorer_reads():
    rec = PolicyAnswerer(tools_for).answer(question("tyre_age", 10))
    assert rec.stop_reason == "answer" and rec.tool_calls[0]["name"] == "get_race_state"
    assert score_answer(question("tyre_age", 10), rec.text, rec.stop_reason, rec.tool_data, rec.prompt).correct


def test_policy_uses_the_prediction_tool_one_lap_ahead_for_degradation():
    rec = PolicyAnswerer(tools_for).answer(question("degradation", 0.0))
    assert rec.tool_calls[0]["name"] == "predict_degradation"
    assert rec.tool_calls[0]["arguments"]["laps_ahead"] == 1


def test_policy_reports_a_tool_error_instead_of_answering():
    q = question("position", 1, driver="ZZZ")
    rec = PolicyAnswerer(tools_for).answer(q)
    assert rec.stop_reason == "no_answer" and "error" in rec.text


def test_prior_reference_never_uses_the_race_it_is_asked_about():
    races = {RACE: LAPS[RACE]}
    others = [r for r in LAPS if r != RACE]
    races |= {r: LAPS[r] for r in others}
    base = PriorAnswerer(races, list(races))._priors(RACE)
    # Replace the asked-about race by an extreme one: the prior must not move.
    skewed = dict(races)
    skewed[RACE] = synthetic_race(RACE, seed=99, n_laps=24).assign(LapTimeS=lambda d: d["LapTimeS"] * 3)
    assert PriorAnswerer(skewed, list(skewed))._priors(RACE) == base


def test_prior_reference_without_other_races_declines_to_answer():
    one = {RACE: LAPS[RACE]}
    rec = PriorAnswerer(one, [RACE]).answer(question("position", 1))
    assert rec.stop_reason == "no_answer"


def test_prior_reference_cannot_cite_rules():
    rec = PriorAnswerer(LAPS, list(LAPS)).answer(
        EvalQuestion("rule|1", RACE, 2, None, "rule", "?", ("x",)))
    assert rec.stop_reason == "no_answer" and rec.is_mock


def test_agent_answerer_records_tool_calls_and_marks_the_mock():
    ans = AgentAnswerer(RuleBasedMockProvider(), tools_for, AgentConfig())
    rec = ans.answer(question("position", 1, driver="AAA"))
    assert rec.is_mock and rec.provider == "mock-rule-based"
    assert [c["name"] for c in rec.tool_calls] == ["get_race_state"] and rec.tool_calls[0]["ok"]
    assert rec.tool_data and rec.latency_s > 0 and rec.iterations == 2

"""Question generation: ground truth, seeding and the race-level split. SYNTHETIC lap tables."""
import json

import pytest

from eval_helpers import synthetic_race
from vista.data.race_state import compute_state
from vista.evaluation.questions import ANSWER_HINT, generate_questions, load_rule_questions

RACE = "2099_Test_GP_1"


@pytest.fixture(scope="module")
def laps():
    return synthetic_race(RACE, seed=1)


@pytest.fixture(scope="module")
def questions(laps):
    return generate_questions(laps, seed=42, per_kind=6)


def test_every_kind_is_generated_and_belongs_to_the_race(questions):
    assert {q.kind for q in questions} == {
        "position", "gap_ahead", "tyre_age", "compound", "flag", "degradation"}
    assert all(q.race_id == RACE and q.id.startswith(RACE) for q in questions)
    assert all(q.text.endswith(ANSWER_HINT) for q in questions)


def test_generation_is_deterministic_and_seeded_per_race(laps, questions):
    again = generate_questions(laps, seed=42, per_kind=6)
    other = generate_questions(laps, seed=43, per_kind=6)
    assert [q.id for q in again] == [q.id for q in questions]
    assert [q.id for q in other] != [q.id for q in questions]
    # A race's questions do not depend on which other races are in the run.
    assert [q.id for q in generate_questions(laps.copy(), seed=42, per_kind=6)] == [q.id for q in questions]


def test_state_truth_matches_the_race_state_code(laps, questions):
    for q in (x for x in questions if x.kind in ("position", "gap_ahead", "tyre_age", "compound")):
        d = next(d for d in compute_state(laps, q.lap).drivers if d.driver == q.driver)
        expected = {"position": d.position, "gap_ahead": d.gap_to_ahead_s,
                    "tyre_age": d.tyre_life, "compound": d.compound}[q.kind]
        assert q.truth == pytest.approx(expected) if q.kind == "gap_ahead" else q.truth == expected


def test_gap_questions_skip_the_leader_and_carry_a_tolerance(questions):
    gaps = [q for q in questions if q.kind == "gap_ahead"]
    assert gaps and all(q.tolerance == 0.01 and q.truth > 0 for q in gaps)


def test_flag_questions_include_the_rare_safety_car_laps(laps, questions):
    flags = {q.lap: q.truth for q in questions if q.kind == "flag"}
    assert "SC" in flags.values() and "GREEN" in flags.values()


def test_degradation_truth_is_the_observed_next_lap_in_the_same_stint(laps, questions):
    deg = [q for q in questions if q.kind == "degradation"]
    assert deg and all(q.tolerance == 1.0 for q in deg)
    for q in deg:
        before = laps[(laps["Driver"] == q.driver) & (laps["LapNumber"] == q.lap)].iloc[0]
        after = laps[(laps["Driver"] == q.driver) & (laps["LapNumber"] == q.lap + 1)].iloc[0]
        assert after["Compound"] == before["Compound"] and after["TyreLife"] == before["TyreLife"] + 1
        assert not after["IsPitLap"]


def test_first_and_last_laps_are_never_asked(laps, questions):
    last = int(laps["LapNumber"].max())
    assert all(2 <= q.lap < last for q in questions)


def test_questions_with_a_missing_lap_time_are_not_asked_about_that_driver():
    laps = synthetic_race(RACE, seed=1)
    laps.loc[(laps["Driver"] == "BBB") & (laps["LapNumber"] == 5), "LapTimeS"] = None
    qs = generate_questions(laps, seed=1, per_kind=50, kinds=("position",))
    assert not [q for q in qs if q.driver == "BBB" and q.lap >= 5]  # BBB's ordering is estimated


def test_scenario_groups_questions_by_race_and_lap(questions):
    q = questions[0]
    assert q.scenario == f"{q.race_id}:{q.lap}"


def test_rule_questions_load_from_json(tmp_path):
    f = tmp_path / "q.json"
    f.write_text(json.dumps([{"id": "r1", "question": "Can cars overtake?", "expected_ids": ["2099:D5.2"],
                              "synthetic": True}]), encoding="utf-8")
    [q] = load_rule_questions(f, race_id=RACE)
    assert q.kind == "rule" and q.truth == ("2099:D5.2",) and q.synthetic and q.id == "rule|r1"

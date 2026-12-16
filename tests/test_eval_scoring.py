"""Answer parsing and failure categories. All answers here are hand-written examples."""
import pytest

from vista.evaluation.questions import EvalQuestion
from vista.evaluation.scoring import extract_value, score_answer


def q(kind, truth, tol=0.0):
    return EvalQuestion(f"x|{kind}", "R", 5, "AAA", kind, "?", truth, tol)


@pytest.mark.parametrize("kind,text,expected", [
    ("position", "AAA is in position 3 on SOFT tyres.", 3),
    ("position", "He is P7 right now.", 7),
    ("position", "Currently 4th.", 4),
    ("position", "AAA leads.", 1),
    ("position", "Some words.\nANSWER: 12", 12),
    ("gap_ahead", "AAA is 0.099 s behind the car ahead.", 0.099),
    ("gap_ahead", "About 1.5 seconds behind.", 1.5),
    ("gap_ahead", "Roughly 2 seconds.\nANSWER: 2.25", 2.25),
    ("tyre_age", "tyres aged 9 laps", 9),
    ("tyre_age", "The tyres are 14 laps old.", 14),
    ("tyre_age", "ANSWER: 6", 6),
    ("compound", "on MEDIUM tyres aged 9 laps", "MEDIUM"),
    ("compound", "He runs the hard compound.", "HARD"),
    ("compound", "ANSWER: soft", "SOFT"),
    ("flag", "the flag is GREEN.", "GREEN"),
    ("flag", "A virtual safety car is out.", "VSC"),
    ("flag", "The safety car is deployed.", "SC"),
    ("flag", "Yellow flags.", "YELLOW"),
    ("degradation", "the development baseline predicts a lap time 0.728 s versus the reference pace", 0.728),
    ("degradation", "AAA is 0.099 s behind. Predicted delta is +0.73 s.", 0.73),
    ("degradation", "Predicted delta: -0.2 s.\nANSWER: -0.2", -0.2),
])
def test_value_extraction_over_several_phrasings(kind, text, expected):
    assert extract_value(kind, text) == expected


def test_answer_line_beats_the_rest_of_the_text():
    assert extract_value("position", "He started 5th but is in position 3.\nANSWER: 2") == 2


def test_citation_digits_are_not_read_as_values():
    assert extract_value("tyre_age", "Per D7.2 [rule:2099:D7.2] tyres aged 4 laps") == 4


def test_no_extractable_value_is_none():
    assert extract_value("gap_ahead", "I am not sure.") is None


def score(question, text, tool_data=None, stop="answer"):
    return score_answer(question, text, stop, tool_data or [], "Question: ?\nContext: race_id=R lap=5 driver=AAA")


def test_correct_exact_and_tolerance():
    assert score(q("position", 3), "position 3", [{"p": 3}]).correct
    s = score(q("gap_ahead", 0.5, 0.01), "0.505 s", [{"g": 0.505}])
    assert s.correct and s.abs_error == pytest.approx(0.005)
    assert not score(q("gap_ahead", 0.5, 0.01), "0.52 s", [{"g": 0.52}]).correct


def test_abstention_and_missing_value_are_no_answer_not_a_guess():
    s = score(q("position", 3), "I can't give a supported answer to that.", stop="abstained")
    assert not s.answered and not s.correct and s.category == "no_answer"
    s = score(q("position", 3), "Hard to say.", [{"p": 3}])
    assert s.answered and s.category == "no_answer"


def test_wrong_without_tool_data_is_an_unsupported_claim():
    s = score(q("tyre_age", 9), "tyres aged 4 laps")
    assert s.category == "unsupported_claim" and s.unsupported_numbers == ("4",)


def test_wrong_but_from_tool_data_is_a_misread_not_a_hallucination():
    s = score(q("tyre_age", 9), "tyres aged 4 laps", [{"other_driver_age": 4}])
    assert s.category == "misread_tool" and not s.unsupported_numbers


def test_supported_but_far_prediction_is_a_prediction_error():
    s = score(q("degradation", 0.2, 1.0), "predicts a lap time 2.5 s", [{"predicted_delta_s": 2.5}])
    assert s.category == "prediction_error" and s.abs_error == pytest.approx(2.3)


def test_numbers_from_the_question_are_not_unsupported():
    s = score(q("position", 3), "position 5", [])  # lap 5 is in the question context
    assert s.unsupported_numbers == ()


def test_rule_scoring():
    r = EvalQuestion("rule|1", "R", 2, None, "rule", "?", ("2099:D5.2",))
    assert score(r, "Not allowed [rule:2099:D5.2].", [{"chunks": []}]).correct
    assert score(r, "Not allowed.", [{"chunks": []}]).category == "rule_not_cited"
    assert score(r, "See [rule:2099:D6.1].", [{"chunks": []}]).category == "rule_wrong_cite"
    assert score(r, "[rule:2099:D5.2] and [rule:2099:D6.1]", []).category == "rule_wrong_cite"
    assert score(r, "x", [], stop="abstained").category == "no_answer"

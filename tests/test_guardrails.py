"""Guardrail unit tests. Tool results here are hand-written, not real race data."""
from decimal import Decimal

from vista.copilot.guardrails import (
    ABSTENTION_PREFIX,
    abstain,
    check_citations,
    check_numbers,
    extract_citations,
    extract_numbers,
    retrieved_ids,
    should_abstain,
    supported_numbers,
)

STATE = {"lap": 10, "drivers": [{"driver": "ALP", "gap_to_ahead_s": 1.153, "tyre_life": 4}],
         "is_demo": True, "note": None}
RULES = {"chunks": [{"id": "2099:D5.2", "text": "Cars may not overtake. See clause 5.2."}]}


def test_extract_numbers_ignores_citation_tags_and_identifiers():
    text = "Lap 10: gap is 1.153 s [rule:2099:D5.2] and -0.5 elsewhere"
    assert extract_numbers(text) == ["10", "1.153", "-0.5"]
    assert extract_numbers("car ALP2 and 3rd lap") == []  # digits glued to words are not claims


def test_supported_numbers_collects_values_and_numbers_inside_strings():
    allowed = supported_numbers([STATE, RULES], "Question: what at lap 12?")
    assert {Decimal("10"), Decimal("1.153"), Decimal("4"), Decimal("5.2"), Decimal("12")} <= allowed
    assert Decimal("1") not in allowed  # booleans are not numbers


def test_numbers_match_at_the_precision_the_answer_uses():
    allowed = supported_numbers([STATE])
    assert check_numbers("ALP is 1.153 s behind on lap 10", allowed) == []
    assert check_numbers("ALP is about 1.15 s behind", allowed) == []  # rounds to 1.15
    assert check_numbers("ALP is about 1.2 s behind", allowed) == []  # rounds to 1.2
    bad = check_numbers("ALP is 1.3 s behind", allowed)
    assert [v.value for v in bad] == ["1.3"] and bad[0].kind == "number"


def test_derived_numbers_are_rejected_unless_a_tool_returned_them():
    allowed = supported_numbers([{"a": 1.5, "b": 2.0}])
    assert [v.value for v in check_numbers("together that is 3.5", allowed)] == ["3.5"]


def test_citations_must_come_from_retrieved_chunks():
    ids = retrieved_ids([STATE, RULES])
    assert ids == {"2099:D5.2"}
    assert extract_citations("see [rule:2099:D5.2] and [rule:2099:D9.9]") == [
        "2099:D5.2", "2099:D9.9"]
    bad = check_citations("see [rule:2099:D5.2] and [rule:2099:D9.9] and [rule:2099:D9.9]", ids)
    assert [v.value for v in bad] == ["2099:D9.9"]  # reported once
    assert check_citations("no citation at all", ids) == []


def test_abstention_policy_and_text():
    none_bad = check_citations("fine", set())
    assert not should_abstain(none_bad, evidence_calls=2, require_evidence=True)
    assert should_abstain(none_bad, evidence_calls=0, require_evidence=True)
    assert not should_abstain(none_bad, evidence_calls=0, require_evidence=False)
    bad = check_numbers("it is 9.9", set())
    assert should_abstain(bad, evidence_calls=1, require_evidence=False)
    text = abstain(bad, evidence_calls=1)
    assert text.startswith(ABSTENTION_PREFIX) and "9.9" not in text and "numbers" in text
    assert "No data or rules" in abstain([], evidence_calls=0)
    assert "Tool errors: get_race_state: boom." in abstain(
        [], evidence_calls=0, errors=["get_race_state: boom"])

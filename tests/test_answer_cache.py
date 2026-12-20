"""Answer cache and resumable runs. SYNTHETIC lap tables and a scripted provider."""
from __future__ import annotations

import contextlib

import pytest

from eval_helpers import pool
from vista.copilot.provider import QuotaExhaustedError
from vista.copilot.types import ProviderResponse
from vista.evaluation.ablations import EvalSettings
from vista.evaluation.answer_cache import CachedAnswerer
from vista.evaluation.answerers import AnswerRecord
from vista.evaluation.questions import EvalQuestion
from vista.evaluation.runner import RunInputs, run_evaluation

Q = EvalQuestion(id="q1", race_id="r", lap=3, driver="AAA", kind="position",
                 text="What position?", truth=1, tolerance=0.0)


class Counting:
    def __init__(self, fail=False):
        self.calls, self.fail = 0, fail

    def answer(self, q):
        self.calls += 1
        if self.fail:
            raise QuotaExhaustedError("daily quota reached")
        return AnswerRecord("P1", "answer", provider="p", prompt="x")


def test_a_second_ask_is_served_from_disk(tmp_path):
    inner = Counting()
    a = CachedAnswerer(inner, tmp_path, "gemini:m", "D|a|True")
    first = a.answer(Q)
    again = CachedAnswerer(inner, tmp_path, "gemini:m", "D|a|True").answer(Q)
    assert inner.calls == 1 and first == again


def test_a_failed_question_is_not_cached(tmp_path):
    a = CachedAnswerer(Counting(fail=True), tmp_path, "gemini:m", "D|a|True")
    with contextlib.suppress(QuotaExhaustedError):
        a.answer(Q)
    assert not list((tmp_path / "gemini_m").glob("*.json"))


def test_a_different_configuration_or_provider_does_not_share_answers(tmp_path):
    inner = Counting()
    CachedAnswerer(inner, tmp_path, "gemini:m", "D|a|True").answer(Q)
    CachedAnswerer(inner, tmp_path, "gemini:m", "C|a|True").answer(Q)
    CachedAnswerer(inner, tmp_path, "gemini:other", "D|a|True").answer(Q)
    assert inner.calls == 3


class Limited:
    """A provider with a daily budget of requests; a real run is resumed after it is used up."""

    name = "limited"
    is_mock = False

    def __init__(self, budget):
        self.budget = budget
        self.used = 0

    def complete(self, messages, tools):
        if self.used >= self.budget:
            raise QuotaExhaustedError("daily quota reached")
        self.used += 1
        return ProviderResponse(content="I cannot answer.")


def test_a_run_stopped_by_the_daily_quota_resumes_from_the_cache(tmp_path):
    laps = pool(3)
    races = list(laps)
    settings = EvalSettings(per_kind=2, n_boot=50)
    inputs = lambda: RunInputs(laps, races[:1], None, False, cache_dir=tmp_path)  # noqa: E731

    day1 = Limited(budget=5)
    with pytest.raises(QuotaExhaustedError):
        run_evaluation(inputs(), settings, provider=day1)
    assert day1.used == 5

    day2 = Limited(budget=10_000)
    result = run_evaluation(inputs(), settings, provider=day2)
    assert result.summary["rows"]
    total = sum(1 for _ in (tmp_path / "limited").glob("*.json"))
    assert total >= 5  # day one's answers were kept
    assert day2.used == total - 5  # and cost nothing the second day


def test_an_empty_cached_answer_is_never_served_and_is_asked_again(tmp_path):
    class Scripted:
        calls = 0

        def answer(self, q):
            self.calls += 1
            return AnswerRecord("" if self.calls == 1 else "P1", "answer", provider="p", prompt="x")

    inner = Scripted()
    first = CachedAnswerer(inner, tmp_path, "gemini:m", "A||False").answer(Q)
    assert first.text == ""  # the stored empty record (as from an older run)
    second = CachedAnswerer(inner, tmp_path, "gemini:m", "A||False").answer(Q)
    assert second.text == "P1" and inner.calls == 2
    assert CachedAnswerer(inner, tmp_path, "gemini:m", "A||False").answer(Q).text == "P1"
    assert inner.calls == 2  # and the real answer replaced it


def test_the_cache_scope_does_not_depend_on_the_order_a_set_happens_to_iterate_in():
    from vista.evaluation.ablations import AblationConfig
    from vista.evaluation.runner import cache_scope

    cfg = AblationConfig("D", "x", frozenset({"search_rules", "predict_degradation", "get_race_state"}), True)
    assert cache_scope(cfg) == "D|get_race_state,predict_degradation,search_rules|True"
    assert cache_scope(AblationConfig("A", "x", frozenset(), False)) == "A||False|no-tools-prompt"

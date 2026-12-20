"""Score an answer against a question's ground truth and say why it failed.

Answers are free text, so a value is extracted first. A trailing 'ANSWER: <value>' line is used
when present (the questions ask for it); otherwise kind-specific patterns are tried. Extraction is
the fragile part of scoring free text: the patterns are unit-tested on several phrasings, and an
answer with no extractable value counts as wrong ("no_answer"), never as a guess in the system's
favour. When running a real language model, check a sample of extractions by hand.

Failure categories (a wrong answer gets exactly one):
- no_answer: abstained, hit the iteration cap, or gave no extractable value
- unsupported_claim: wrong, and it used numbers no tool returned, or no tool returned any data
- misread_tool: wrong although its numbers all came from tool data (for example the wrong driver)
- prediction_error: a supported prediction that was outside the tolerance of what happened
- rule_not_cited / rule_wrong_cite: the rule questions
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any, Literal

from vista.copilot.guardrails import (
    check_numbers,
    extract_citations,
    supported_numbers,
)
from vista.copilot.guardrails.numbers import CITATION_TAG
from vista.evaluation.questions import EvalQuestion

Category = Literal[
    "no_answer", "unsupported_claim", "misread_tool", "prediction_error",
    "rule_not_cited", "rule_wrong_cite",
]
COMPOUNDS = ("INTERMEDIATE", "SOFT", "MEDIUM", "HARD", "WET")
ANSWER_LINE = re.compile(r"^\s*ANSWER\s*:\s*(.+?)\s*$", re.IGNORECASE | re.MULTILINE)
_NUM = r"[+-]?\d+(?:\.\d+)?"


@dataclass(frozen=True)
class Score:
    answered: bool
    correct: bool
    value: float | int | str | None
    abs_error: float | None
    category: Category | None
    unsupported_numbers: tuple[str, ...]
    cited_ids: tuple[str, ...]


def _first(pattern: str, text: str, flags: int = re.IGNORECASE) -> str | None:
    m = re.search(pattern, text, flags)
    return m.group(1) if m else None


def _position(text: str) -> int | None:
    for pat in (r"position\s*(?:is\s*)?(?:P)?(\d+)\b", r"\bP(\d{1,2})\b", r"\b(\d+)(?:st|nd|rd|th)\b",
                r"^\s*(\d+)\s*$"):
        v = _first(pat, text, re.IGNORECASE | re.MULTILINE)
        if v is not None:
            return int(v)
    return 1 if re.search(r"\b(?:leads|leading|in the lead|is the leader)\b", text, re.IGNORECASE) else None


def _seconds(text: str) -> float | None:
    v = _first(rf"({_NUM})\s*(?:s|sec|secs|seconds)\b", text) or _first(rf"^\s*({_NUM})\s*$", text, re.MULTILINE)
    return None if v is None else float(v)


def _tyre_age(text: str) -> int | None:
    for pat in (r"aged\s+(\d+)", r"(\d+)\s*[- ]?laps?[- ]old", r"\bage\s+(?:of\s+)?(\d+)",
                r"^\s*(\d+)\s*(?:laps?)?\s*$"):
        v = _first(pat, text, re.IGNORECASE | re.MULTILINE)
        if v is not None:
            return int(v)
    return None


def _compound(text: str) -> str | None:
    best: tuple[int, str] | None = None
    for c in COMPOUNDS:
        m = re.search(rf"\b{c}\b", text, re.IGNORECASE)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), c)
    return None if best is None else best[1]


FLAG_WORDS = (
    ("VSC", r"virtual safety car|\bvsc\b"), ("SC", r"safety car|\bsc\b"), ("RED", r"\bred\b"),
    ("YELLOW", r"\byellow\b"), ("GREEN", r"\bgreen\b"),
)


def _flag(text: str) -> str | None:
    best: tuple[int, str] | None = None
    for name, pat in FLAG_WORDS:
        m = re.search(pat, text, re.IGNORECASE)
        if m and (best is None or m.start() < best[0]):
            best = (m.start(), name)
    return None if best is None else best[1]


def _degradation(text: str) -> float | None:
    v = _first(rf"(?:delta|lap time|predict\w*)[^0-9+\-\n]{{0,40}}({_NUM})\s*(?:s|sec|secs|seconds)\b", text)
    if v is None:
        v = _first(rf"^\s*({_NUM})\s*(?:s|sec|secs|seconds)?\s*$", text, re.MULTILINE)
    return None if v is None else float(v)


def _yes_no(text: str) -> str | None:
    """YES or NO only when the answer line or a line of the text STARTS with it. A "no" buried in a
    sentence ("there is no way to know") is not an answer."""
    m = re.search(r"^\s*(?:answer\s*:\s*)?(yes|no)\b", text, re.IGNORECASE | re.MULTILINE)
    return None if m is None else m.group(1).upper()


EXTRACTORS = {
    "position": _position, "gap_ahead": _seconds, "tyre_age": _tyre_age,
    "compound": _compound, "flag": _flag, "degradation": _degradation, "undercut": _yes_no,
}


def extract_value(kind: str, text: str) -> float | int | str | None:
    """The answer's value for `kind`, or None. Citation tags are ignored."""
    clean = CITATION_TAG.sub(" ", text)
    fn = EXTRACTORS[kind]
    lines = ANSWER_LINE.findall(clean)
    if lines:
        v = fn(lines[-1])
        if v is not None:
            return v
    return fn(clean)


def unsupported(text: str, tool_data: list[dict[str, Any]], prompt: str) -> tuple[str, ...]:
    """Numbers in `text` that no tool returned and the question did not contain."""
    allowed = supported_numbers(tool_data, prompt)
    return tuple(v.value for v in check_numbers(text, allowed))


def score_answer(
    q: EvalQuestion, text: str, stop_reason: str, tool_data: list[dict[str, Any]], prompt: str,
) -> Score:
    """`tool_data` is the data of every successful tool call; `stop_reason` is how the run ended."""
    cited = tuple(dict.fromkeys(extract_citations(text)))
    answered = stop_reason == "answer" and bool(text.strip())
    unsup = unsupported(text, tool_data, prompt) if answered else ()
    if q.kind == "rule":
        return _score_rule(q, answered, cited, unsup)
    value = extract_value(q.kind, text) if answered else None
    if value is None:
        return Score(answered, False, None, None, "no_answer", unsup, cited)
    abs_error: float | None = None
    if isinstance(q.truth, float | int) and not isinstance(q.truth, bool) and q.kind in (
        "gap_ahead", "degradation", "position", "tyre_age"
    ):
        abs_error = abs(float(value) - float(q.truth))
        correct = abs_error <= q.tolerance if q.tolerance else abs_error == 0
    else:
        correct = str(value).upper() == str(q.truth).upper()
    if correct:
        return Score(True, True, value, abs_error, None, unsup, cited)
    ungrounded = bool(unsup) or not tool_data
    if ungrounded:
        cat: Category = "unsupported_claim"
    elif q.kind in ("degradation", "undercut"):
        cat = "prediction_error"
    else:
        cat = "misread_tool"
    return Score(True, False, value, abs_error, cat, unsup, cited)


def _score_rule(q: EvalQuestion, answered: bool, cited: tuple[str, ...], unsup: tuple[str, ...]) -> Score:
    expected = set(q.truth) if isinstance(q.truth, tuple) else set()
    if not answered:
        return Score(False, False, None, None, "no_answer", unsup, cited)
    if not cited:
        return Score(True, False, None, None, "rule_not_cited", unsup, cited)
    if not set(cited) & expected or not set(cited) <= expected:
        return Score(True, False, ",".join(cited), None, "rule_wrong_cite", unsup, cited)
    return Score(True, True, ",".join(cited), None, None, unsup, cited)

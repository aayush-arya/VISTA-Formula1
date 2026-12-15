"""Number check: every number in an answer must appear in a tool result or in the question.

Citation tags like [rule:2099:D5.2] are removed first, because their digits are identifiers, not
claims. Numbers are compared at the precision the answer uses (half-up), so "1.15" is supported by
1.153 only if it rounds to it. Derived numbers (sums, percentages) are NOT accepted unless a tool
returned them: this is deliberately strict, so the model has to ask a tool for arithmetic.
"""
from __future__ import annotations

import re
from collections.abc import Iterable
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from vista.copilot.guardrails.result import Violation

CITATION_TAG = re.compile(r"\[rule:[^\]]*\]")
NUMBER = re.compile(r"(?<![\w.:])-?\d+(?:\.\d+)?(?!\w)")


def extract_numbers(text: str) -> list[str]:
    """Numbers as written in the text (strings, so precision is preserved)."""
    return NUMBER.findall(CITATION_TAG.sub(" ", text))


def _walk(value: Any) -> Iterable[str]:
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int | float):
        yield repr(value) if isinstance(value, float) else str(value)
    elif isinstance(value, str):
        yield from NUMBER.findall(value)
    elif isinstance(value, dict):
        for v in value.values():
            yield from _walk(v)
    elif isinstance(value, list | tuple):
        for v in value:
            yield from _walk(v)


def supported_numbers(tool_results: Iterable[dict[str, Any]], *extra_text: str) -> set[Decimal]:
    """Every number the answer is allowed to use: tool-result values and numbers in `extra_text`."""
    found: set[Decimal] = set()
    for token in [t for r in tool_results for t in _walk(r)] + [
        n for t in extra_text for n in extract_numbers(t)
    ]:
        try:
            found.add(Decimal(token))
        except ArithmeticError:
            continue
    return found


def _decimals(token: str) -> int:
    return len(token.split(".")[1]) if "." in token else 0


def _supported(token: str, allowed: set[Decimal]) -> bool:
    shown = Decimal(token)
    quantum = Decimal(1).scaleb(-_decimals(token))
    return any(v == shown or v.quantize(quantum, rounding=ROUND_HALF_UP) == shown for v in allowed)


def check_numbers(answer: str, allowed: set[Decimal]) -> list[Violation]:
    return [
        Violation("number", t, f"{t} does not appear in any tool result or in the question")
        for t in extract_numbers(answer)
        if not _supported(t, allowed)
    ]

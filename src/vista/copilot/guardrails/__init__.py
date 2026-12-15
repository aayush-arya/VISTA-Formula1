"""Guardrails: independent checks on a copilot answer, each unit-tested on its own."""
from vista.copilot.guardrails.abstention import ABSTENTION_PREFIX, abstain, should_abstain
from vista.copilot.guardrails.citations import (
    check_citations,
    extract_citations,
    retrieved_ids,
)
from vista.copilot.guardrails.numbers import check_numbers, extract_numbers, supported_numbers
from vista.copilot.guardrails.result import Violation

__all__ = [
    "ABSTENTION_PREFIX",
    "Violation",
    "abstain",
    "check_citations",
    "check_numbers",
    "extract_citations",
    "extract_numbers",
    "retrieved_ids",
    "should_abstain",
    "supported_numbers",
]

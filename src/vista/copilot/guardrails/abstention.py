"""Abstention: when an answer cannot be supported, say so instead of guessing."""
from __future__ import annotations

from collections.abc import Sequence

from vista.copilot.guardrails.result import Violation

ABSTENTION_PREFIX = "I can't give a supported answer to that."


def should_abstain(violations: Sequence[Violation], evidence_calls: int, require_evidence: bool) -> bool:
    """Abstain when checks failed, or when evidence is required and no tool was ever called."""
    return bool(violations) or (require_evidence and evidence_calls == 0)


def abstain(
    violations: Sequence[Violation], evidence_calls: int, errors: Sequence[str] = ()
) -> str:
    """The abstention text. It never repeats unsupported numbers as if they were facts.

    `errors` are tool failure messages; they are shown because they explain why nothing was found.
    """
    if evidence_calls == 0:
        why = f" Tool errors: {'; '.join(errors)}." if errors else ""
        return f"{ABSTENTION_PREFIX} No data or rules were retrieved to support an answer.{why}"
    kinds = sorted({v.kind for v in violations})
    detail = " and ".join(f"{k}s" for k in kinds) if kinds else "claims"
    return (
        f"{ABSTENTION_PREFIX} My draft contained {detail} that the retrieved data and rules do "
        "not support, so I am not stating it."
    )

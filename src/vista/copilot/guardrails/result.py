from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Violation:
    """One thing wrong with an answer. `kind` is 'number' or 'citation'."""

    kind: str
    value: str
    reason: str

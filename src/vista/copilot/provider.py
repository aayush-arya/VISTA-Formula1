"""LLM provider interface and test doubles.

Real providers implement `LLMProvider`. They live outside this module so the core library has no
vendor dependency and tests never call a network.
"""
from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Protocol

from vista.copilot.types import Message, ProviderResponse, ToolSpec


class LLMProvider(Protocol):
    name: str
    is_mock: bool  # True for scripted or rule-based doubles; surfaced in the UI and in logs

    def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ProviderResponse: ...


class ProviderExhaustedError(RuntimeError):
    """A scripted provider was asked for more turns than it was given."""


class QuotaExhaustedError(RuntimeError):
    """A real provider's daily quota is used up. Work already done is kept; resume later."""


class ProviderError(RuntimeError):
    """A real provider failed in a way retrying will not fix (bad request, bad key, ...)."""


@dataclass
class ScriptedProvider:
    """Returns pre-written responses in order. For unit tests: fully deterministic."""

    responses: list[ProviderResponse]
    name: str = "scripted"
    is_mock: bool = True
    calls: list[list[Message]] = field(default_factory=list)
    _next: int = 0

    def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ProviderResponse:
        self.calls.append(list(messages))
        if self._next >= len(self.responses):
            raise ProviderExhaustedError(f"script has only {len(self.responses)} responses")
        response = self.responses[self._next]
        self._next += 1
        return response

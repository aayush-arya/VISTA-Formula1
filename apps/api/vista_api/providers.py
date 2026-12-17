"""Chooses the copilot's language-model provider. The choice is made on the server from the
environment; a browser can never pick a provider, so it cannot spend the owner's free quota."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from vista.copilot.gemini import build_gemini_factory
from vista.copilot.mock import RuleBasedMockProvider
from vista.copilot.provider import LLMProvider, ProviderError

PROVIDERS = ("mock", "gemini")


@dataclass(frozen=True)
class ProviderChoice:
    name: Literal["mock", "gemini"]
    model: str | None
    is_mock: bool
    sends_prompts_off_device: bool
    make: Callable[[], LLMProvider]  # a fresh provider per chat (real ones hold conversation state)


def build_provider_choice(name: str) -> ProviderChoice:
    """Raises ProviderError when a real provider is selected but not configured (no key, no SDK)."""
    if name == "gemini":
        make = build_gemini_factory()
        model = getattr(make(), "model", None)
        return ProviderChoice("gemini", model, False, True, make)
    if name == "mock":
        return ProviderChoice("mock", None, True, False, RuleBasedMockProvider)
    raise ProviderError(f"unknown copilot provider {name!r}; use one of {PROVIDERS}")

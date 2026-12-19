from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends, HTTPException

from vista.copilot.provider import ProviderError
from vista.copilot.tools import ToolRegistry
from vista_api.copilot_service import build_copilot_tools
from vista_api.providers import ProviderChoice, build_provider_choice
from vista_api.repository import DemoRepository, LocalRepository, Repository
from vista_api.settings import Settings


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()


@lru_cache
def get_repo() -> Repository:
    s = get_settings()
    return DemoRepository(s.demo_dir) if s.data_mode == "demo" else LocalRepository(s.laps_dir, s.eval_dir, s.footage_dir)


_TOOLS: dict[tuple[str, str, str, str], ToolRegistry] = {}


def get_copilot_tools(
    repo: Annotated[Repository, Depends(get_repo)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ToolRegistry:
    """Tool set for the copilot. Fitting the model is done once per data location, then reused."""
    key = (
        settings.data_mode, str(settings.demo_dir), str(settings.laps_dir),
        str(settings.safety_car_laps_dir),
    )
    if key not in _TOOLS:
        _TOOLS[key] = build_copilot_tools(repo, settings)
    return _TOOLS[key]


@lru_cache
def _cached_choice(name: str) -> ProviderChoice:
    return build_provider_choice(name)


def provider_status(settings: Settings) -> tuple[ProviderChoice | None, str | None]:
    """The configured provider, or None plus a reason (a missing key is never echoed)."""
    try:
        return _cached_choice(settings.copilot_provider), None
    except ProviderError as exc:
        return None, str(exc)


def get_provider_choice(settings: Annotated[Settings, Depends(get_settings)]) -> ProviderChoice:
    choice, detail = provider_status(settings)
    if choice is None:
        raise HTTPException(status_code=503, detail=detail or "copilot provider unavailable")
    return choice

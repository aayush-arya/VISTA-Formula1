from __future__ import annotations

from functools import lru_cache
from typing import Annotated

from fastapi import Depends

from vista.copilot.tools import ToolRegistry
from vista_api.copilot_service import build_copilot_tools
from vista_api.repository import DemoRepository, LocalRepository, Repository
from vista_api.settings import Settings


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()


@lru_cache
def get_repo() -> Repository:
    s = get_settings()
    return DemoRepository(s.demo_dir) if s.data_mode == "demo" else LocalRepository(s.laps_dir, s.eval_dir)


_TOOLS: dict[tuple[str, str, str], ToolRegistry] = {}


def get_copilot_tools(
    repo: Annotated[Repository, Depends(get_repo)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> ToolRegistry:
    """Tool set for the copilot. Fitting the model is done once per data location, then reused."""
    key = (settings.data_mode, str(settings.demo_dir), str(settings.laps_dir))
    if key not in _TOOLS:
        _TOOLS[key] = build_copilot_tools(repo, settings)
    return _TOOLS[key]

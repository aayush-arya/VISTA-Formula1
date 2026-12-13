from __future__ import annotations

from functools import lru_cache

from vista_api.repository import DemoRepository, LocalRepository, Repository
from vista_api.settings import Settings


@lru_cache
def get_settings() -> Settings:
    return Settings.from_env()


@lru_cache
def get_repo() -> Repository:
    s = get_settings()
    return DemoRepository(s.demo_dir) if s.data_mode == "demo" else LocalRepository(s.laps_dir)

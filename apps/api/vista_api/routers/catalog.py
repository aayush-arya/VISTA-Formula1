"""Static registries served to the UI: data sources and models. Facts live in configs/*.json."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends

from vista_api.deps import get_settings
from vista_api.schemas import DataSource, ModelCard
from vista_api.settings import Settings

router = APIRouter(tags=["catalog"])


def _load(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else []


@router.get("/data/sources", response_model=list[DataSource])
def data_sources(settings: Annotated[Settings, Depends(get_settings)]) -> list[DataSource]:
    return [DataSource(**d) for d in _load(settings.configs_dir / "data_sources.json")]


@router.get("/models", response_model=list[ModelCard])
def models(settings: Annotated[Settings, Depends(get_settings)]) -> list[ModelCard]:
    return [ModelCard(**m) for m in _load(settings.configs_dir / "model_registry.json")]

"""Wires the copilot's tools to the API's data: laps, a fitted model and the rules corpus."""
from __future__ import annotations

import pandas as pd
import yaml

from vista.copilot.rules import RuleIndex, load_chunks_json, load_local_corpus
from vista.copilot.tools import ToolContext, ToolRegistry, build_registry
from vista.models.degradation import FittedDegradation, fit_degradation
from vista_api.repository import NotFoundError, Repository
from vista_api.settings import Settings


def holdout_race_id(settings: Settings) -> str | None:
    path = settings.configs_dir / "races.yaml"
    if not path.exists():
        return None
    value = yaml.safe_load(path.read_text(encoding="utf-8")).get("holdout_race_id")
    return str(value) if value else None


def fit_for_copilot(repo: Repository, holdout: str | None) -> FittedDegradation | None:
    """Fit on every available race EXCEPT the held-out one, so predictions never use it."""
    frames = []
    for race in repo.list_races():
        if race.id == holdout:
            continue
        df = repo.get_laps(race.id).copy()
        df["RaceId"] = race.id
        frames.append(df)
    if not frames:
        return None
    try:
        return fit_degradation(pd.concat(frames, ignore_index=True))
    except ValueError:
        return None  # too little clean data; the tool then reports "no degradation model"


def load_rules(settings: Settings) -> RuleIndex | None:
    if settings.data_mode == "demo":
        path = settings.demo_dir / "rules" / "demo_rules.json"
        return RuleIndex(load_chunks_json(path)) if path.exists() else None
    chunks = load_local_corpus(settings.regulations_dir) if settings.regulations_dir.exists() else []
    return RuleIndex(chunks) if chunks else None


def build_copilot_tools(repo: Repository, settings: Settings) -> ToolRegistry:
    def laps_for(race_id: str) -> pd.DataFrame:
        try:
            df = repo.get_laps(race_id).copy()
        except NotFoundError as exc:
            raise LookupError(race_id) from exc
        df["RaceId"] = race_id
        return df

    ctx = ToolContext(
        laps_for=laps_for,
        degradation=fit_for_copilot(repo, holdout_race_id(settings)),
        rules=load_rules(settings),
        is_demo=repo.is_demo,
    )
    return build_registry(ctx)

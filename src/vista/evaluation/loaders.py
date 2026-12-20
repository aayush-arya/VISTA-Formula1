"""Load lap tables (Parquet from the data layer, or the demo bundle's JSON) and a provider."""
from __future__ import annotations

import importlib
import json
from pathlib import Path

import pandas as pd
import yaml

from vista.copilot.provider import LLMProvider


def load_laps(directory: Path) -> dict[str, pd.DataFrame]:
    """Every race in `directory` (*.parquet or *.json), keyed by file stem, with a RaceId column."""
    out: dict[str, pd.DataFrame] = {}
    for f in sorted(directory.glob("*.parquet")):
        out[f.stem] = pd.read_parquet(f).assign(RaceId=f.stem)
    for f in sorted(directory.glob("*.json")):
        out[f.stem] = pd.DataFrame(json.loads(f.read_text(encoding="utf-8"))).assign(RaceId=f.stem)
    if not out:
        raise FileNotFoundError(f"no lap tables in {directory}")
    return out


def load_undercut_training(directories: list[Path], holdout: str | None) -> dict[str, pd.DataFrame]:
    """Undercut attempts of every race in `directories`, except the held-out race, which is never read.

    Used to train the undercut tool, one leave-one-race-out fit per evaluated race.
    """
    from vista.data.pit_events import LAP_COLUMNS, undercut_attempts
    from vista.data.track_events import load_races

    races = load_races([d for d in directories if d.exists()], holdout, columns=tuple(LAP_COLUMNS))
    return {rid: undercut_attempts(laps, rid)[0] for rid, laps in races.items()}


def holdout_race(races_yaml: Path) -> str | None:
    if not races_yaml.exists():
        return None
    value = (yaml.safe_load(races_yaml.read_text(encoding="utf-8")) or {}).get("holdout_race_id")
    return str(value) if value else None


def load_provider(spec: str) -> LLMProvider:
    """Build a provider from 'package.module:factory'. The factory takes no arguments.

    This is how a real model is plugged in without the repository naming any vendor: write an
    adapter that implements `LLMProvider`, read its key from an environment variable inside the
    factory, and pass the dotted path here.
    """
    module_name, _, attr = spec.partition(":")
    if not module_name or not attr:
        raise ValueError("provider must look like 'package.module:factory'")
    provider = getattr(importlib.import_module(module_name), attr)()
    for needed in ("name", "is_mock", "complete"):
        if not hasattr(provider, needed):
            raise TypeError(f"{spec} did not return an LLMProvider (missing {needed!r})")
    return provider  # type: ignore[no-any-return]

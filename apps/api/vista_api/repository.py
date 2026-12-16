"""Data access for the API: a committed synthetic demo bundle, or downloaded real lap tables."""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Protocol

import pandas as pd

from vista_api.schemas import ClipSummary, EvalRun, OverlayClip, RaceSummary


class NotFoundError(LookupError):
    pass


class Repository(Protocol):
    is_demo: bool

    def list_races(self) -> list[RaceSummary]: ...
    def get_laps(self, race_id: str) -> pd.DataFrame: ...
    def get_overlay(self, clip_id: str) -> OverlayClip: ...
    def list_eval_runs(self) -> list[EvalRun]: ...


class DemoRepository:
    """Reads the committed, SYNTHETIC bundle in demo_bundle/."""

    is_demo = True

    def __init__(self, root: Path) -> None:
        self.root = root

    def list_races(self) -> list[RaceSummary]:
        path = self.root / "races.json"
        if not path.exists():
            return []
        return [RaceSummary(**r) for r in json.loads(path.read_text(encoding="utf-8"))]

    def get_laps(self, race_id: str) -> pd.DataFrame:
        if race_id not in {r.id for r in self.list_races()}:
            raise NotFoundError(f"unknown race {race_id!r}")
        return pd.DataFrame(json.loads((self.root / "laps" / f"{race_id}.json").read_text(encoding="utf-8")))

    def get_overlay(self, clip_id: str) -> OverlayClip:
        path = self.root / "overlay" / f"{clip_id}.json"
        if not path.exists():
            raise NotFoundError(f"unknown clip {clip_id!r}")
        return OverlayClip(**json.loads(path.read_text(encoding="utf-8")))

    def list_eval_runs(self) -> list[EvalRun]:
        return [EvalRun(**json.loads(f.read_text(encoding="utf-8")))
                for f in sorted((self.root / "eval").glob("*.json"))]


class LocalRepository:
    """Reads real lap tables downloaded to data/processed/laps (git-ignored). No overlays yet."""

    is_demo = False

    def __init__(self, laps_dir: Path, eval_dir: Path | None = None) -> None:
        self.laps_dir = laps_dir
        self.eval_dir = eval_dir

    def list_races(self) -> list[RaceSummary]:
        races = []
        for f in sorted(self.laps_dir.glob("*.parquet")):
            df = pd.read_parquet(f, columns=["Year", "Event", "LapNumber", "Driver"])
            races.append(RaceSummary(
                id=f.stem, name=str(df["Event"].iloc[0]), year=int(df["Year"].iloc[0]),
                laps=int(df["LapNumber"].max()), drivers=int(df["Driver"].nunique()),
                source="openf1", is_demo=False, clips=[],
            ))
        return races

    def get_laps(self, race_id: str) -> pd.DataFrame:
        path = self.laps_dir / f"{race_id}.parquet"
        if not path.resolve().is_relative_to(self.laps_dir.resolve()) or not path.exists():
            raise NotFoundError(f"unknown race {race_id!r}")
        return pd.read_parquet(path)

    def get_overlay(self, clip_id: str) -> OverlayClip:
        raise NotFoundError(f"no overlay for clip {clip_id!r} (perception arrives in a later phase)")

    def list_eval_runs(self) -> list[EvalRun]:
        """Runs saved by scripts/run_eval.py. A malformed file is skipped, not allowed to break the API."""
        if self.eval_dir is None or not self.eval_dir.exists():
            return []
        runs = []
        for f in sorted(self.eval_dir.glob("*.json")):
            try:
                runs.append(EvalRun(**json.loads(f.read_text(encoding="utf-8"))))
            except (ValueError, TypeError):
                logging.getLogger(__name__).warning("skipping unreadable evaluation run %s", f.name)
        return runs


__all__ = ["ClipSummary", "DemoRepository", "LocalRepository", "NotFoundError", "Repository"]

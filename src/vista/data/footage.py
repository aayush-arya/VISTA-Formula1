"""Manifest of race footage held LOCALLY. Footage is never committed or redistributed: the folder is
git-ignored and this module only describes and locates what the user has put there.

`<footage dir>/manifest.json`:

    {"clips": [{
        "id": "monza-laps-10-15", "race_id": "2023_Italian_Grand_Prix", "title": "Monza, laps 10-15",
        "file": "monza-laps-10-15.mp4", "start_lap": 10, "end_lap": 15,
        "duration_s": 540.0,                              # optional; the player reads it otherwise
        "lap_starts_s": [0.0, 91.2, 182.9, ...],          # optional; see below
        "source_note": "Where it came from and the licence it is held under"
    }]}

`lap_starts_s` is the simplest video-to-telemetry alignment: the video time at which each lap from
`start_lap` to `end_lap` begins, read off by hand. It is an annotation by a person, not a measured
sync, and any alignment error is only reported once Phase 6 measures it.
"""
from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Self

from pydantic import BaseModel, Field, ValidationError, field_validator, model_validator

log = logging.getLogger(__name__)

MANIFEST_NAME = "manifest.json"
MEDIA_TYPES = {".mp4": "video/mp4", ".webm": "video/webm"}
_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class FootageClip(BaseModel):
    id: str
    race_id: str
    title: str = Field(min_length=1, max_length=120)
    file: str
    start_lap: int = Field(ge=1)
    end_lap: int = Field(ge=1)
    duration_s: float | None = Field(default=None, gt=0)
    lap_starts_s: list[float] | None = None
    source_note: str = ""

    @field_validator("id")
    @classmethod
    def _id_is_safe(cls, v: str) -> str:
        if not _ID.fullmatch(v):
            raise ValueError("id must be 1-64 letters, digits, '_' or '-'")
        return v

    @field_validator("file")
    @classmethod
    def _file_is_a_plain_video_name(cls, v: str) -> str:
        if v != Path(v).name or v in (".", "..") or "\\" in v or "/" in v:
            raise ValueError("file must be a bare file name inside the footage folder")
        if Path(v).suffix.lower() not in MEDIA_TYPES:
            raise ValueError(f"file must end in one of {sorted(MEDIA_TYPES)}")
        return v

    @model_validator(mode="after")
    def _laps_are_consistent(self) -> Self:
        if self.end_lap < self.start_lap:
            raise ValueError("end_lap must not be before start_lap")
        starts = self.lap_starts_s
        if starts is not None:
            if len(starts) != self.end_lap - self.start_lap + 1:
                raise ValueError("lap_starts_s needs one time per lap from start_lap to end_lap")
            if starts[0] < 0 or any(b <= a for a, b in zip(starts, starts[1:], strict=False)):
                raise ValueError("lap_starts_s must start at 0 or later and strictly increase")
        return self

    @property
    def media_type(self) -> str:
        return MEDIA_TYPES[Path(self.file).suffix.lower()]


def load_manifest(footage_dir: Path) -> list[FootageClip]:
    """Valid clips from the manifest. A missing manifest means no footage; a bad entry is skipped
    with a warning so one typo cannot hide the other clips."""
    path = footage_dir / MANIFEST_NAME
    if not path.is_file():
        return []
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
        entries = raw["clips"]
        if not isinstance(entries, list):
            raise TypeError("'clips' must be a list")
    except (ValueError, KeyError, TypeError) as exc:
        log.warning("ignoring unreadable footage manifest %s: %s", path, exc)
        return []
    clips: list[FootageClip] = []
    seen: set[str] = set()
    for i, entry in enumerate(entries):
        try:
            clip = FootageClip(**entry)
        except (ValidationError, TypeError) as exc:
            log.warning("skipping footage manifest entry %d: %s", i, exc)
            continue
        if clip.id in seen:
            log.warning("skipping duplicate footage clip id %r", clip.id)
            continue
        seen.add(clip.id)
        clips.append(clip)
    return clips


def clip_path(footage_dir: Path, clip: FootageClip) -> Path | None:
    """The video file for `clip`, or None if it is absent or resolves outside the footage folder."""
    root = footage_dir.resolve()
    path = (footage_dir / clip.file).resolve()
    if not path.is_relative_to(root) or not path.is_file():
        return None
    return path

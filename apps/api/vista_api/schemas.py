"""Pydantic response models. These define the OpenAPI contract the web client is generated from."""
from __future__ import annotations

from pydantic import BaseModel, Field


class Health(BaseModel):
    status: str
    version: str
    data_mode: str = Field(description="'demo' = synthetic bundle, 'local' = downloaded real data")
    is_demo: bool = Field(description="True when every number shown is synthetic demo data")


class ClipSummary(BaseModel):
    id: str
    title: str
    start_lap: int
    end_lap: int
    duration_s: float


class RaceSummary(BaseModel):
    id: str
    name: str
    year: int
    laps: int
    drivers: int
    source: str = Field(description="'synthetic', 'openf1', ...")
    is_demo: bool
    clips: list[ClipSummary]


class LapOut(BaseModel):
    driver: str
    driver_number: int | None
    lap: int
    lap_time_s: float | None
    compound: str | None
    tyre_life: int | None
    is_pit_lap: bool
    track_status: str | None


class DriverStateOut(BaseModel):
    driver: str
    driver_number: int | None
    position: int
    gap_to_leader_s: float
    gap_to_ahead_s: float | None
    last_lap_s: float | None
    compound: str | None
    tyre_life: int | None
    pit_stops: int | None
    estimated: bool = Field(description="True if any lap time up to this lap was missing and filled")


class RaceStateOut(BaseModel):
    race_id: str
    lap: int
    flag: str
    is_demo: bool
    drivers: list[DriverStateOut]
    focus: DriverStateOut | None = Field(default=None, description="Requested driver, if any")


class OverlayBox(BaseModel):
    driver: str
    x: float
    y: float
    w: float
    h: float
    gap_ahead_s: float | None


class OverlayFrame(BaseModel):
    t: float
    lap: int
    flag: str
    boxes: list[OverlayBox]


class OverlayClip(BaseModel):
    clip_id: str
    fps: int
    is_demo: bool
    note: str
    frames: list[OverlayFrame]

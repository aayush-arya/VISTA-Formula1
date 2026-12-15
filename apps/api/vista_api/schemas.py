"""Pydantic response models. These define the OpenAPI contract the web client is generated from."""
from __future__ import annotations

from typing import Annotated, Any, Literal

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


class DataSource(BaseModel):
    id: str
    name: str
    provides: str
    access: str
    licence: str
    redistribution: str = Field(description="'never', 'derived_only' or 'yes'")
    redistribution_note: str
    status: str = Field(description="'in_use', 'optional' or 'planned'")


class ModelMetric(BaseModel):
    label: str
    value: float
    unit: str


class ModelCard(BaseModel):
    id: str
    name: str
    family: str
    status: str = Field(description="'baseline' or 'planned'")
    method: str
    metric_name: str
    metrics: list[ModelMetric]
    evidence: str = Field(description="Experiment log entry the numbers come from, or empty")
    limitation: str
    card: str = Field(description="Path of the model card document, or empty")


class EvalRow(BaseModel):
    config: str = Field(description="Ablation configuration letter, A to E")
    system: str
    error_rate: float
    ci_low: float
    ci_high: float
    n: int


class ErrorShare(BaseModel):
    category: str
    share: float


class FailureCase(BaseModel):
    id: str
    title: str
    detail: str


class EvalRun(BaseModel):
    id: str
    title: str
    is_demo: bool
    note: str
    n_questions: int
    metric: str
    rows: list[EvalRow]
    error_analysis: list[ErrorShare]
    failures: list[FailureCase]


class ChatRequest(BaseModel):
    race_id: str
    lap: int = Field(ge=1)
    driver: str | None = Field(default=None, description="Driver code to focus on")
    question: str = Field(min_length=2, max_length=500)
    provider: Literal["mock"] = Field(
        default="mock", description="'mock' is a rule-based stand-in, not a language model"
    )


class TokenEventOut(BaseModel):
    type: Literal["token"] = "token"
    text: str


class ToolCallEventOut(BaseModel):
    type: Literal["tool_call"] = "tool_call"
    id: str
    name: str
    arguments: dict[str, Any]


class ToolResultEventOut(BaseModel):
    type: Literal["tool_result"] = "tool_result"
    id: str
    name: str
    ok: bool
    data: dict[str, Any]
    error: str | None
    latency_s: float


class CitationEventOut(BaseModel):
    type: Literal["citation"] = "citation"
    id: str
    article: str
    title: str
    text: str
    synthetic: bool


class ViolationOut(BaseModel):
    kind: str
    value: str
    reason: str


class DoneEventOut(BaseModel):
    type: Literal["done"] = "done"
    answer: str
    stop_reason: Literal["answer", "abstained", "iteration_cap"]
    violations: list[ViolationOut]
    iterations: int
    provider: str
    is_mock: bool


ChatEvent = Annotated[
    TokenEventOut | ToolCallEventOut | ToolResultEventOut | CitationEventOut | DoneEventOut,
    Field(discriminator="type"),
]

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
    duration_s: float = Field(description="Clip length in seconds; 0 when unknown (the player reads it)")
    has_video: bool = Field(
        default=False, description="True when a local video file is held for this clip"
    )
    lap_starts_s: list[float] | None = Field(
        default=None,
        description="Hand-annotated video time at which each lap from start_lap begins, if known",
    )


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
    provider: str | None = Field(default=None, description="What answered, e.g. a stand-in or a model")
    is_mock: bool = Field(default=False, description="True for offline stand-ins, which are not LLMs")
    answered_rate: float | None = None
    unsupported_rate: float | None = Field(
        default=None, description="Share of answers containing a number no tool returned")
    ref: str | None = Field(default=None, description="Reference configuration for the paired difference")
    diff_vs_ref: float | None = Field(default=None, description="Error rate minus the reference's, paired")
    diff_lo: float | None = None
    diff_hi: float | None = None


class ErrorShare(BaseModel):
    category: str
    share: float
    config: str | None = Field(default=None, description="Configuration the share belongs to")
    count: int | None = None


class FailureCase(BaseModel):
    id: str
    title: str
    detail: str
    config: str | None = None
    kind: str | None = None
    category: str | None = None
    question: str | None = None
    expected: str | None = None
    answer: str | None = None


class KindRow(BaseModel):
    config: str
    kind: str
    n: int
    error_rate: float
    mae: float | None = Field(default=None, description="Mean absolute error for numeric questions")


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
    by_kind: list[KindRow] = []
    races: list[str] = []
    holdout_used: bool = False
    seed: int | None = None
    skipped_kinds: list[str] = []


class ChatRequest(BaseModel):
    race_id: str
    lap: int = Field(ge=1)
    driver: str | None = Field(default=None, description="Driver code to focus on")
    question: str = Field(min_length=2, max_length=500)


class DegradationRequest(BaseModel):
    race_id: str
    driver: str = Field(description="Driver code")
    lap: int = Field(ge=1, description="Lap at which the driver's current tyre is read")
    laps_ahead: int = Field(default=0, ge=0, le=20, description="Predict this many laps later")


class DegradationOut(BaseModel):
    race_id: str
    driver: str
    lap: int
    laps_ahead: int
    compound: str
    tyre_life_at_prediction: int
    predicted_delta_s: float = Field(
        description="Predicted lap time minus the race's reference pace, in seconds"
    )
    meaning: str
    model: str = Field(description="Which model produced it; a development baseline")
    trained_on: list[str] = Field(description="Races the model was fitted on (never the held-out one)")
    n_training_laps: int
    is_demo: bool = Field(description="True when computed from the synthetic demo bundle")
    caveat: str


class SafetyCarRequest(BaseModel):
    race_id: str
    lap: int = Field(ge=1, description="Lap just completed; the chance is for the laps after it")
    laps_ahead: int = Field(default=10, ge=1, le=20, description="Window for 'at least one'")


class SafetyCarOut(BaseModel):
    race_id: str
    lap: int
    laps_ahead: int = Field(description="Window actually used (cut short at the end of the race)")
    safety_car_running: bool = Field(
        description="A safety car or red flag is already running, so none can start"
    )
    yellow_flag_this_lap: bool
    chance_next_lap_percent: float | None = Field(
        description="Chance a safety car starts on the next lap; null while one is running"
    )
    chance_within_laps_ahead_percent: float | None
    note: str | None = None
    model: str
    n_training_races: int
    safety_car_starts_seen: int = Field(description="Safety-car starts the model was fitted on")
    race_in_training_data: bool = Field(
        description="True when the model was fitted on this race, so the number is in-sample"
    )
    is_demo: bool
    caveat: str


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


class ErrorEventOut(BaseModel):
    """Sent instead of `done` when the language-model provider fails mid-answer."""

    type: Literal["error"] = "error"
    kind: Literal["quota", "provider"] = Field(
        description="'quota' = the daily free quota is used up; 'provider' = any other failure"
    )
    message: str


class CopilotInfo(BaseModel):
    provider: Literal["mock", "gemini"]
    model: str | None
    is_mock: bool = Field(description="True for the rule-based stand-in, which is not a language model")
    available: bool
    detail: str | None = Field(default=None, description="Why it is unavailable; never contains a key")
    sends_prompts_off_device: bool = Field(
        description="True when questions and tool results are sent to a third-party API"
    )


ChatEvent = Annotated[
    TokenEventOut
    | ToolCallEventOut
    | ToolResultEventOut
    | CitationEventOut
    | DoneEventOut
    | ErrorEventOut,
    Field(discriminator="type"),
]

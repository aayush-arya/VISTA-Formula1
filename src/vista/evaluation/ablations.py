"""Ablation configurations A to E: which tools a system gets and whether guardrails are on.

A  model only: no tools, no guardrails (an ungrounded model)
B  + rules retrieval
C  + the trained prediction tool
D  + race state (a telemetry-derived stand-in for video-derived state until Phase 6)
E  a rule-based policy over the same tools, no language model
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

import yaml

TOOL_NAMES = frozenset({"get_race_state", "predict_degradation", "predict_undercut", "search_rules"})
_CORE = frozenset({"get_race_state", "predict_degradation", "search_rules"})


@dataclass(frozen=True)
class AblationConfig:
    key: str
    label: str
    tools: frozenset[str]
    guardrails: bool
    kind: Literal["llm", "policy"] = "llm"

    def __post_init__(self) -> None:
        unknown = self.tools - TOOL_NAMES
        if unknown:
            raise ValueError(f"config {self.key}: unknown tools {sorted(unknown)}")


DEFAULT_ABLATIONS = (
    AblationConfig("A", "LLM only", frozenset(), guardrails=False),
    AblationConfig("B", "+ rules retrieval", frozenset({"search_rules"}), guardrails=True),
    AblationConfig("C", "+ prediction tools", frozenset({"search_rules", "predict_degradation"}), True),
    AblationConfig("D", "+ race state (video-state stand-in)", _CORE, guardrails=True),
    AblationConfig("E", "Rule-based policy, no LLM", _CORE, guardrails=False, kind="policy"),
)


@dataclass(frozen=True)
class EvalSettings:
    seed: int = 42
    per_kind: int = 12
    gap_tol_s: float = 0.01
    degradation_tol_s: float = 1.0
    n_boot: int = 2000
    kinds: tuple[str, ...] | None = None  # None: the state and degradation kinds
    undercut_per_race: int = 8  # at most this many undercut questions per race
    ablations: tuple[AblationConfig, ...] = DEFAULT_ABLATIONS


def load_settings(path: Path) -> EvalSettings:
    raw = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    tol = raw.get("tolerances", {})
    configs = tuple(
        AblationConfig(
            key=str(a["key"]), label=str(a["label"]), tools=frozenset(a.get("tools", [])),
            guardrails=bool(a.get("guardrails", True)), kind=a.get("kind", "llm"),
        )
        for a in raw.get("ablations", [])
    ) or DEFAULT_ABLATIONS
    keys = [c.key for c in configs]
    if len(set(keys)) != len(keys):
        raise ValueError(f"duplicate ablation keys: {keys}")
    return EvalSettings(
        seed=int(raw.get("seed", 42)), per_kind=int(raw.get("per_kind", 12)),
        gap_tol_s=float(tol.get("gap_s", 0.01)), degradation_tol_s=float(tol.get("degradation_s", 1.0)),
        n_boot=int(raw.get("n_boot", 2000)), ablations=configs,
        kinds=tuple(raw["kinds"]) if raw.get("kinds") else None,
        undercut_per_race=int(raw.get("undercut_per_race", 8)),
    )

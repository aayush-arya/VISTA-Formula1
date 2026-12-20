"""Run the ablation configurations over a question set and summarise with uncertainty.

Split rules enforced here:
- Questions come from whole races. The held-out race is refused unless `final=True`, and a final
  run may only use the held-out race.
- The degradation model used for a race's questions is fitted on the OTHER development races
  only (leave-one-race-out). The held-out race is never in a training pool.

Statistics: the error indicator of each question is bootstrapped by resampling whole
race-and-lap scenarios (questions about one scenario share state, so they are not independent).
Differences between configurations are PAIRED: both systems answer the same questions, and the
same resampled scenarios are used for both. Few races means wide intervals; they are reported
as they are.
"""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

from vista.copilot.agent import AgentConfig
from vista.copilot.mock import RuleBasedMockProvider
from vista.copilot.provider import LLMProvider
from vista.copilot.rules import RuleIndex
from vista.copilot.tools import ToolContext, Tools, build_registry
from vista.evaluation.ablations import AblationConfig, EvalSettings
from vista.evaluation.answer_cache import CachedAnswerer
from vista.evaluation.answerers import (
    AgentAnswerer,
    Answerer,
    AnswerRecord,
    PolicyAnswerer,
    PriorAnswerer,
)
from vista.evaluation.questions import (
    LAP_KINDS,
    EvalQuestion,
    Kind,
    generate_questions,
    undercut_questions,
)
from vista.evaluation.scoring import Score, score_answer
from vista.evaluation.uncertainty import cluster_bootstrap_mean
from vista.models.degradation import FittedDegradation, fit_degradation
from vista.models.undercut import DEFAULT_FEATURES, FEATURE_SETS, UndercutModel, fit_undercut

CATEGORY_LABELS = {
    "no_answer": "No answer",
    "unsupported_claim": "Unsupported claim",
    "misread_tool": "Misread tool result",
    "prediction_error": "Prediction error",
    "rule_not_cited": "Rule not cited",
    "rule_wrong_cite": "Wrong rule cited",
}
FAILURES_PER_CATEGORY = 2
FAILURES_PER_CONFIG = 6


class HoldoutError(RuntimeError):
    """Raised when a run would touch the held-out race outside a final run."""


def check_split(eval_races: list[str], holdout: str | None, final: bool) -> None:
    if final:
        if holdout is None or eval_races != [holdout]:
            raise HoldoutError("a final run must evaluate exactly the held-out race and nothing else")
        return
    if holdout is not None and holdout in eval_races:
        raise HoldoutError(
            f"{holdout} is the held-out race. It is only used in a final run (pass final=True)."
        )


@dataclass
class RunInputs:
    laps_by_race: dict[str, pd.DataFrame]  # every available race; RaceId is added if missing
    eval_races: list[str]
    holdout: str | None = None
    final: bool = False
    rules: RuleIndex | None = None
    rule_questions: list[EvalQuestion] = field(default_factory=list)
    synthetic: bool = False
    cache_dir: Path | None = None  # resumable answers for a real provider
    progress: Callable[[str], None] | None = None
    undercut_training: dict[str, pd.DataFrame] | None = None  # attempts of every non-held-out race


@dataclass
class RunResult:
    summary: dict[str, Any]
    records: list[dict[str, Any]]


class _Tooling:
    """Per-race tool registries. The model is fitted once per evaluated race, leave-one-out."""

    def __init__(self, inputs: RunInputs) -> None:
        self.inputs = inputs
        self.laps = {
            r: df.assign(RaceId=r) if "RaceId" not in df else df
            for r, df in inputs.laps_by_race.items()
        }
        self._fits: dict[str, FittedDegradation | None] = {}
        self._undercut: dict[str, UndercutModel | None] = {}

    def pool(self, race_id: str) -> list[str]:
        """Development races usable for training when evaluating `race_id`."""
        return [r for r in self.laps if r != self.inputs.holdout and r != race_id]

    def fit(self, race_id: str) -> FittedDegradation | None:
        if race_id not in self._fits:
            pool = self.pool(race_id)
            try:
                self._fits[race_id] = (
                    fit_degradation(pd.concat([self.laps[r] for r in pool], ignore_index=True))
                    if pool else None
                )
            except ValueError:
                self._fits[race_id] = None
        return self._fits[race_id]

    def undercut_fit(self, race_id: str) -> UndercutModel | None:
        """Fitted on every other non-held-out race: never on the race being asked about."""
        if race_id not in self._undercut:
            tables = {
                r: t for r, t in (self.inputs.undercut_training or {}).items()
                if r != race_id and r != self.inputs.holdout and len(t)
            }
            try:
                self._undercut[race_id] = (
                    fit_undercut(list(tables.values()), FEATURE_SETS[DEFAULT_FEATURES], list(tables))
                    if tables else None
                )
            except ValueError:
                self._undercut[race_id] = None
        return self._undercut[race_id]

    def tools_for(self, allowed: frozenset[str]) -> Callable[[str], Tools]:
        cache: dict[str, Tools] = {}

        def laps_for(race_id: str) -> pd.DataFrame:
            if race_id not in self.laps:
                raise LookupError(race_id)
            return self.laps[race_id]

        def factory(race_id: str) -> Tools:
            if race_id not in cache:
                ctx = ToolContext(
                    laps_for=laps_for, rules=self.inputs.rules,
                    degradation=self.fit(race_id) if "predict_degradation" in allowed else None,
                    undercut=self.undercut_fit(race_id) if "predict_undercut" in allowed else None,
                    is_demo=self.inputs.synthetic,
                )
                cache[race_id] = build_registry(
                    ctx, rules="search_rules" in allowed,
                    predictions="predict_degradation" in allowed, state="get_race_state" in allowed,
                    undercut="predict_undercut" in allowed,
                )
            return cache[race_id]

        return factory


def cache_scope(cfg: AblationConfig) -> str:
    """Identifies a configuration in the answer cache. The tool names are SORTED: a frozenset of
    strings iterates in a different order in every Python process, which silently made some saved
    answers unreachable on the next run."""
    scope = f"{cfg.key}|{','.join(sorted(cfg.tools))}|{cfg.guardrails}"
    if not cfg.tools:
        scope += "|no-tools-prompt"  # answers made under the old prompt must not be reused
    return scope


def build_answerer(
    cfg: AblationConfig, tooling: _Tooling, dev_races: list[str], provider: LLMProvider | None,
) -> Answerer:
    tools_for = tooling.tools_for(cfg.tools)
    if cfg.kind == "policy":
        return PolicyAnswerer(tools_for)
    if provider is None and not cfg.tools:
        # Offline stand-in for "a model with no tools": a reference that only knows typical values.
        return PriorAnswerer(tooling.laps, dev_races)
    guard = cfg.guardrails
    agent_cfg = AgentConfig(number_check=guard, citation_check=guard, require_evidence=guard)
    return AgentAnswerer(provider or RuleBasedMockProvider(), tools_for, agent_cfg)


def _truth_json(q: EvalQuestion) -> Any:
    return list(q.truth) if isinstance(q.truth, tuple) else q.truth


def _record(cfg: AblationConfig, q: EvalQuestion, rec: AnswerRecord, sc: Score) -> dict[str, Any]:
    return {
        "config": cfg.key, "id": q.id, "race_id": q.race_id, "lap": q.lap, "driver": q.driver,
        "kind": q.kind, "scenario": q.scenario, "question": q.text, "truth": _truth_json(q),
        "answered": sc.answered, "correct": sc.correct, "value": sc.value,
        "abs_error": sc.abs_error, "category": sc.category,
        "unsupported_numbers": list(sc.unsupported_numbers), "cited_ids": list(sc.cited_ids),
        "stop_reason": rec.stop_reason, "provider": rec.provider, "is_mock": rec.is_mock,
        "tools": [c["name"] for c in rec.tool_calls], "iterations": rec.iterations,
        "latency_s": rec.latency_s, "answer": rec.text,
    }


def _shown(v: Any) -> str:
    return "none" if v is None else ", ".join(map(str, v)) if isinstance(v, list) else str(v)


def summarise(
    records: list[dict[str, Any]], configs: tuple[AblationConfig, ...], settings: EvalSettings
) -> dict[str, Any]:
    df = pd.DataFrame(records)
    ref = configs[0].key
    order = sorted(df["id"].unique())
    per = {c.key: df[df["config"] == c.key].set_index("id").loc[order] for c in configs}
    scenarios = per[ref]["scenario"].to_numpy()
    err = {k: (~d["correct"].astype(bool)).to_numpy(dtype=float) for k, d in per.items()}

    rows, by_kind, shares, failures = [], [], [], []
    for c in configs:
        d = per[c.key]
        mean, lo, hi = cluster_bootstrap_mean(err[c.key], scenarios, settings.n_boot, settings.seed)
        answered = d["answered"].astype(bool)
        row: dict[str, Any] = {
            "config": c.key, "system": c.label, "provider": str(d["provider"].iloc[0]),
            "is_mock": bool(d["is_mock"].any()), "n": len(d),
            "error_rate": round(mean, 4), "ci_low": round(lo, 4), "ci_high": round(hi, 4),
            "answered_rate": round(float(answered.mean()), 4),
            "unsupported_rate": (
                round(float((d.loc[answered, "unsupported_numbers"].map(len) > 0).mean()), 4)
                if answered.any() else None
            ),
            "ref": ref,
        }
        if c.key != ref:
            dm, dlo, dhi = cluster_bootstrap_mean(
                err[c.key] - err[ref], scenarios, settings.n_boot, settings.seed)
            row |= {"diff_vs_ref": round(dm, 4), "diff_lo": round(dlo, 4), "diff_hi": round(dhi, 4)}
        rows.append(row)

        for kind, g in d.groupby("kind", sort=True):
            mae = g["abs_error"].dropna()
            by_kind.append({
                "config": c.key, "kind": kind, "n": len(g),
                "error_rate": round(float((~g["correct"].astype(bool)).mean()), 4),
                "mae": None if mae.empty else round(float(mae.mean()), 4),
            })

        wrong = d[~d["correct"].astype(bool)]
        counts = Counter(wrong["category"])
        for cat, n in sorted(counts.items(), key=lambda kv: (-kv[1], kv[0])):
            shares.append({"config": c.key, "category": CATEGORY_LABELS[cat],
                           "share": round(n / len(wrong), 4), "count": int(n)})
        taken: dict[str, int] = defaultdict(int)
        n_cfg = 0
        for _, r in wrong.iterrows():
            if taken[r["category"]] >= FAILURES_PER_CATEGORY or n_cfg >= FAILURES_PER_CONFIG:
                continue
            taken[r["category"]] += 1
            n_cfg += 1
            truth = _shown(r["truth"] if not isinstance(r["truth"], np.ndarray) else list(r["truth"]))
            ans = str(r["answer"]).replace("\n", " ")
            failures.append({
                "id": f"{c.key}-{n_cfg}", "config": c.key, "kind": r["kind"],
                "category": CATEGORY_LABELS[r["category"]],
                "title": f"{c.key}: {r['kind']}, {CATEGORY_LABELS[r['category']].lower()}",
                "question": str(r["question"]).replace(" Finish with a line 'ANSWER: <value>'.", ""),
                "expected": truth, "answer": ans[:320],
                "detail": f"Expected {truth}. Answered: {ans[:320]}",
            })
    return {"rows": rows, "by_kind": by_kind, "error_analysis": shares, "failures": failures,
            "n_questions": len(order), "n_scenarios": int(len(set(scenarios)))}


def run_evaluation(
    inputs: RunInputs, settings: EvalSettings, *, provider: LLMProvider | None = None,
    run_id: str = "run", title: str | None = None,
) -> RunResult:
    check_split(inputs.eval_races, inputs.holdout, inputs.final)
    tooling = _Tooling(inputs)
    dev_races = [r for r in tooling.laps if r != inputs.holdout]

    questions: list[EvalQuestion] = []
    skipped: list[str] = []
    wanted = settings.kinds or LAP_KINDS
    for race in inputs.eval_races:
        kinds: tuple[Kind, ...] = tuple(k for k in LAP_KINDS if k in wanted)
        if not tooling.pool(race):
            kinds = tuple(k for k in kinds if k != "degradation")
            if "degradation" in wanted and "degradation" not in skipped:
                skipped.append("degradation")
        if kinds:
            questions += generate_questions(
                tooling.laps[race], seed=settings.seed, per_kind=settings.per_kind,
                gap_tol_s=settings.gap_tol_s, degradation_tol_s=settings.degradation_tol_s,
                synthetic=inputs.synthetic, kinds=kinds,
            )
        if "undercut" in wanted:
            questions += undercut_questions(
                tooling.laps[race], seed=settings.seed, per_race=settings.undercut_per_race,
                synthetic=inputs.synthetic,
            )
    if inputs.rules is not None:
        questions += inputs.rule_questions
    if not questions:
        raise ValueError("no questions were generated")

    records: list[dict[str, Any]] = []
    for cfg in settings.ablations:
        answerer = build_answerer(cfg, tooling, dev_races, provider)
        if inputs.cache_dir is not None and provider is not None and cfg.kind == "llm":
            answerer = CachedAnswerer(answerer, inputs.cache_dir, provider.name, cache_scope(cfg),
                                      inputs.progress)
        for i, q in enumerate(questions, 1):
            if inputs.progress and i % 10 == 1:
                inputs.progress(f"config {cfg.key}: question {i} of {len(questions)}")
            rec = answerer.answer(q)
            sc = score_answer(q, rec.text, rec.stop_reason, rec.tool_data, rec.prompt)
            records.append(_record(cfg, q, rec, sc))

    summary = summarise(records, settings.ablations, settings)
    mock_cfgs = [r["config"] for r in summary["rows"] if r["is_mock"]]
    note = (
        "Configurations " + ", ".join(mock_cfgs) + " ran with offline stand-ins (a prior-only "
        "reference, a rule-based mock, a fixed policy). They test the pipeline and the metric and "
        "say nothing about any language model."
        if mock_cfgs else "All configurations used the supplied provider."
    )
    if inputs.synthetic:
        note = "SYNTHETIC races. " + note
    summary |= {
        "id": run_id,
        "title": title or ("Held-out final run" if inputs.final else "Development run"),
        "is_demo": inputs.synthetic, "note": note,
        "metric": (
            "Error rate, lower is better; a missing answer counts as an error. 95% percentile "
            "bootstrap over race-and-lap scenarios. Differences are paired on the same questions."
        ),
        "races": list(inputs.eval_races), "holdout_used": inputs.final, "seed": settings.seed,
        "skipped_kinds": skipped, "provider_note": note,
    }
    return RunResult(summary, records)

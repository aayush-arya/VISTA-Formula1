"""Run the ablation evaluation (configs A to E) and write the results.

Development run (default): questions come from the development races; the held-out race is never
used. Final run (`--final`): evaluates the held-out race only, once, for reporting. Both train the
prediction tool on the other development races only.

Without `--provider`, the language-model configurations use OFFLINE STAND-INS (a prior-only
reference and a rule-based mock). That tests the pipeline and the metric; it says nothing about
any language model. To evaluate a real model, pass `--provider package.module:factory`.

With a real provider, finished answers are cached on disk, so a run that stops (daily request
quota, closed laptop) continues from where it stopped when the same command is run again.
Exit codes: 0 done, 2 refused or cannot start, 3 daily quota reached (run again later),
4 provider error.
"""
from __future__ import annotations

import argparse
import sys
from dataclasses import replace
from pathlib import Path

from vista.copilot.provider import ProviderError, QuotaExhaustedError
from vista.copilot.rules import RuleIndex, load_chunks_json, load_local_corpus
from vista.evaluation.ablations import load_settings
from vista.evaluation.loaders import (
    holdout_race,
    load_laps,
    load_provider,
    load_undercut_training,
)
from vista.evaluation.questions import load_rule_questions
from vista.evaluation.report import format_table, write_run
from vista.evaluation.runner import RunInputs, check_split, run_evaluation

ROOT = Path(__file__).resolve().parents[1]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--config", type=Path, default=ROOT / "configs" / "eval.yaml")
    p.add_argument("--races-config", type=Path, default=ROOT / "configs" / "races.yaml")
    p.add_argument("--laps-dir", type=Path, default=ROOT / "data" / "processed" / "laps")
    p.add_argument("--extra-laps-dir", type=Path, default=ROOT / "data" / "processed" / "safety_car_laps",
                   help="more races used only to train the undercut tool (never evaluated)")
    p.add_argument("--include-extra-races", action="store_true",
                   help="also evaluate on the races in --extra-laps-dir (for the strategy questions, "
                        "which need more races than the five development ones)")
    p.add_argument("--races", help="comma-separated race ids to evaluate (default: all development races)")
    p.add_argument("--final", action="store_true", help="evaluate the held-out race, once, for reporting")
    p.add_argument("--provider", help="package.module:factory for a real LLMProvider")
    p.add_argument("--regulations", type=Path, default=ROOT / "data" / "regulations")
    p.add_argument("--rule-questions", type=Path, help="JSON file of rule questions with expected ids")
    p.add_argument("--synthetic", action="store_true", help="the laps are synthetic (labels the run)")
    p.add_argument("--out", type=Path, default=ROOT / "reports" / "eval")
    p.add_argument("--per-kind", type=int, help="questions per kind per race (overrides the config; use a small number on a free request quota)")
    p.add_argument("--cache-dir", type=Path, help="where finished answers are kept so a stopped run can resume (default: <out>/cache)")
    p.add_argument("--run-id")
    p.add_argument("--title")
    args = p.parse_args()

    settings = load_settings(args.config)
    if args.per_kind:
        settings = replace(settings, per_kind=args.per_kind)
    laps = load_laps(args.laps_dir)
    if args.include_extra_races:
        laps = {**laps, **load_laps(args.extra_laps_dir)}
    holdout = holdout_race(args.races_config)
    dev = [r for r in laps if r != holdout]
    eval_races = [holdout] if args.final and holdout else (
        args.races.split(",") if args.races else dev)
    try:
        check_split(eval_races, holdout, args.final)
    except RuntimeError as exc:
        print(f"refused: {exc}", file=sys.stderr)
        return 2
    missing = [r for r in eval_races if r not in laps]
    if missing:
        print(f"unknown races: {missing}", file=sys.stderr)
        return 2

    rules = None
    rule_qs = []
    if args.rule_questions:
        corpus = (args.regulations / "chunks.json") if (args.regulations / "chunks.json").exists() else None
        chunks = load_chunks_json(corpus) if corpus else load_local_corpus(args.regulations)
        rules = RuleIndex(chunks) if chunks else None
        rule_qs = load_rule_questions(args.rule_questions, race_id=eval_races[0])
    try:
        provider = load_provider(args.provider) if args.provider else None
    except ProviderError as exc:
        print(f"cannot start the provider: {exc}", file=sys.stderr)
        return 2
    undercut_training = None
    if "undercut" in (settings.kinds or ()):
        undercut_training = load_undercut_training([args.laps_dir, args.extra_laps_dir], holdout)
        n = sum(len(t) for t in undercut_training.values())
        print(f"undercut tool trains on {n} attempts in {len(undercut_training)} races "
              "(the race being asked about is always left out)", file=sys.stderr)
    mode = "final" if args.final else "dev"
    run_id = args.run_id or f"{mode}-s{settings.seed}-{'model' if provider else 'offline'}"
    cache_dir = (args.cache_dir or args.out / "cache") if provider else None
    progress = (lambda m: print(m, file=sys.stderr, flush=True)) if provider else None
    try:
        result = run_evaluation(
            RunInputs(laps, eval_races, holdout, args.final, rules, rule_qs, args.synthetic,
                      cache_dir, progress, undercut_training=undercut_training),
            settings, provider=provider, run_id=run_id, title=args.title,
        )
    except QuotaExhaustedError as exc:
        print(f"\nStopped: {exc}\nFinished answers are saved in {cache_dir}. Run the same "
              "command again after the quota resets (midnight Pacific time) to continue.",
              file=sys.stderr)
        return 3
    except ProviderError as exc:
        print(f"\nStopped by a provider error: {exc}\nFinished answers are saved in "
              f"{cache_dir}. Fix the cause and run the same command again.", file=sys.stderr)
        return 4
    summary_path, records_path = write_run(result, args.out)
    print(format_table(result.summary))
    print(f"\nwrote {summary_path}\nwrote {records_path}")
    if args.final:
        print("\nREMINDER: this used the held-out race. Log it in docs/EXPERIMENT_LOG.md and do not re-run to tune.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Write a run to disk and print it as a table."""
from __future__ import annotations

import json
from pathlib import Path

from vista.evaluation.runner import RunResult


def write_run(result: RunResult, out_dir: Path) -> tuple[Path, Path]:
    """`<id>.json` is the summary the API serves; `<id>.questions.jsonl` has every answer."""
    out_dir.mkdir(parents=True, exist_ok=True)
    run_id = result.summary["id"]
    summary_path = out_dir / f"{run_id}.json"
    summary_path.write_text(json.dumps(result.summary, indent=2) + "\n", encoding="utf-8")
    records_path = out_dir / f"{run_id}.questions.jsonl"
    records_path.write_text(
        "\n".join(json.dumps(r, sort_keys=True) for r in result.records) + "\n", encoding="utf-8")
    return summary_path, records_path


def format_table(summary: dict) -> str:
    head = f"{summary['title']}: {summary['n_questions']} questions over {len(summary['races'])} race(s)"
    lines = [head, summary["note"], "",
             f"{'cfg':3} {'system':36} {'provider':22} {'error rate':>10} {'95% CI':>15} {'vs ' + summary['rows'][0]['config']:>20}"]
    for r in summary["rows"]:
        ci = f"[{r['ci_low']:.3f}, {r['ci_high']:.3f}]"
        diff = (f"{r['diff_vs_ref']:+.3f} [{r['diff_lo']:+.3f},{r['diff_hi']:+.3f}]"
                if "diff_vs_ref" in r else "reference")
        lines.append(f"{r['config']:3} {r['system'][:36]:36} {r['provider'][:22]:22} "
                     f"{r['error_rate']:>10.3f} {ci:>15} {diff:>20}")
    return "\n".join(lines)

r"""Diagnose empty replies from a tool-less Gemini call (evaluation configuration A).

In the first real run, 117 of 120 replies from configuration A had empty text, while the
configurations with tools had none. This sends two of the evaluation's own questions with NO tools,
once with the adapter's default output limit and once with a much larger one, and writes the raw
responses to reports/eval/gemini_probe_raw.txt (git-ignored) so the cause can be read from real
output. About 4 requests of the free daily quota. The key is never printed.

    $env:GEMINI_API_KEY = Read-Host "Paste key"
    .\.venv\Scripts\python.exe scripts\gemini_probe_empty.py
"""
from __future__ import annotations

import sys
from pathlib import Path

from vista.copilot.agent import SYSTEM_PROMPT, ChatContext
from vista.copilot.gemini import MAX_OUTPUT_TOKENS, build_gemini_provider
from vista.copilot.provider import ProviderError, QuotaExhaustedError
from vista.copilot.types import Message

OUT = Path(__file__).resolve().parents[1] / "reports" / "eval" / "gemini_probe_raw.txt"
QUESTIONS = [
    ("2023_Abu_Dhabi_Grand_Prix", 2, "HUL", "What position is HUL in after lap 2? Finish with a line 'ANSWER: <value>'."),
    ("2023_Bahrain_Grand_Prix", 20, "VER", "What tyre compound is VER on after lap 20? Finish with a line 'ANSWER: <value>'."),
]


def main() -> int:
    try:
        provider = build_gemini_provider()
    except ProviderError as exc:
        print(f"cannot start: {exc}", file=sys.stderr)
        return 2
    lines: list[str] = [f"model: {provider.model}\n"]
    try:
        for limit in (MAX_OUTPUT_TOKENS, 8192):
            provider.max_output_tokens = limit
            for race, lap, driver, text in QUESTIONS:
                provider._conv = None  # a fresh conversation each time
                provider._last_id = None
                prompt = ChatContext(race, lap, driver).render(text)
                before = (provider.input_tokens, provider.output_tokens)
                out = provider.complete([Message("system", SYSTEM_PROMPT), Message("user", prompt)], [])
                used = (provider.input_tokens - before[0], provider.output_tokens - before[1])
                print(f"limit {limit:5d} | {driver} lap {lap:2d} | text length {len(out.content):4d} | "
                      f"tokens in/out {used[0]}/{used[1]} | {out.content[:70]!r}")
                lines.append(f"=== limit {limit}, {race} lap {lap} {driver}\ntext: {out.content!r}\n"
                             f"tokens in/out: {used}\nraw: {provider.last_raw}\n")
    except QuotaExhaustedError as exc:
        print(f"daily quota reached: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:
        lines.append(f"ERROR {type(exc).__name__}: {exc}\nraw: {provider.last_raw}\n")
        print(f"FAILED: {type(exc).__name__}: {exc}", file=sys.stderr)
    finally:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text("\n".join(lines), encoding="utf-8")
        print(f"wrote {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

"""Check the Gemini adapter with a handful of real requests BEFORE a long evaluation run.

Uses about 3 requests of the free daily quota:
  1. a plain question (checks the key, the model name and the text path),
  2. a question that needs a tool (checks that a function call is parsed),
  3. the tool result sent back (checks the function-result format and the interaction chain).

Run it in your own terminal after setting the key:
    $env:GEMINI_API_KEY = Read-Host "Paste key"
    uv run python scripts/gemini_smoke.py

The key is never printed. If something fails, the raw response is written to
reports/eval/gemini_smoke_raw.txt (git-ignored) so the adapter can be fixed from real output.
"""
from __future__ import annotations

import sys
from pathlib import Path

from vista.copilot.gemini import build_gemini_provider
from vista.copilot.provider import ProviderError, QuotaExhaustedError
from vista.copilot.types import Message, ToolSpec

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "reports" / "eval" / "gemini_smoke_raw.txt"
ADD = ToolSpec(
    "add_numbers", "Adds two integers and returns the sum.",
    {"type": "object", "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}},
     "required": ["a", "b"]},
)


def fail(provider, step: str, exc: BaseException) -> int:
    RAW.parent.mkdir(parents=True, exist_ok=True)
    RAW.write_text(f"step: {step}\nerror: {type(exc).__name__}: {exc}\n\n"
                   f"last raw response:\n{getattr(provider, 'last_raw', '')}\n", encoding="utf-8")
    print(f"FAILED at {step}: {type(exc).__name__}: {exc}\nwrote {RAW}", file=sys.stderr)
    return 1


def main() -> int:
    try:
        provider = build_gemini_provider()
    except ProviderError as exc:
        print(f"cannot start: {exc}", file=sys.stderr)
        return 2
    print(f"model: {provider.model}")
    step = "1 plain question"
    try:
        out = provider.complete(
            [Message("system", "Answer in one short line."),
             Message("user", "Reply with the single word OK.")], [])
        print(f"1. plain question -> {out.content!r}")
        if not out.content.strip():
            raise ProviderError("empty text in the response (the text path may be wrong)")

        step = "2 tool call"
        system = Message("system", "Use the tool for arithmetic. Then answer with the number.")
        user = Message("user", "What is 3 plus 4? Use the add_numbers tool.")
        out = provider.complete([system, user], [ADD])
        print(f"2. tool call -> {[(c.name, c.arguments) for c in out.tool_calls]}")
        if not out.tool_calls:
            raise ProviderError("the model did not call the tool (function calling not parsed?)")
        call = out.tool_calls[0]

        step = "3 tool result"
        history = [system, user, Message("assistant", out.content, out.tool_calls),
                   Message("tool", '{"sum": 7}', tool_call_id=call.id, name=call.name)]
        final = provider.complete(history, [ADD])
        print(f"3. final answer -> {final.content!r}")
        if "7" not in final.content:
            raise ProviderError("the final answer does not contain 7")
    except QuotaExhaustedError as exc:
        print(f"daily quota reached: {exc}", file=sys.stderr)
        return 3
    except Exception as exc:  # report anything, with the raw response for debugging
        return fail(provider, step, exc)
    print(f"\nOK. requests used: {provider.requests}, tokens in/out: "
          f"{provider.input_tokens}/{provider.output_tokens}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

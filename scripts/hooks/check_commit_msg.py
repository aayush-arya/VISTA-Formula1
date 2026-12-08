"""commit-msg hook: enforce Conventional Commits and reject attribution trailers."""
from __future__ import annotations

import re
import sys
from pathlib import Path

TYPES = "build|chore|ci|docs|feat|fix|perf|refactor|revert|style|test"
PATTERN = re.compile(rf"^(?:{TYPES})(?:\([a-z0-9_./-]+\))?!?: .+")
BANNED = re.compile(r"co-authored-by|generated with|claude|anthropic", re.IGNORECASE)


def check(message: str) -> list[str]:
    lines = [ln for ln in message.splitlines() if not ln.startswith("#")]
    text = "\n".join(lines).strip()
    errors: list[str] = []
    if not text:
        return ["empty commit message"]
    first = text.splitlines()[0]
    if first.startswith(("Merge ", "Revert ")):
        return []
    if not PATTERN.match(first):
        errors.append(f"subject is not a Conventional Commit: {first!r}")
    if len(first) > 100:
        errors.append("subject longer than 100 characters")
    if BANNED.search(text):
        errors.append("message contains a banned attribution phrase")
    return errors


def main(argv: list[str]) -> int:
    errors = check(Path(argv[1]).read_text(encoding="utf-8"))
    for err in errors:
        print(f"commit-msg: {err}", file=sys.stderr)
    return 1 if errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))

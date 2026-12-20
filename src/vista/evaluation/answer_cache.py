"""On-disk cache of finished answers, so a long run with a daily request cap can be resumed.

One small JSON file per (provider, configuration, question, prompt). A run that stops part-way
(daily quota, closed laptop) is simply started again: finished questions are read from disk and
cost no requests. The cache also makes a finished run reproducible even when the model is not
deterministic, because it replays the recorded answers.

Only answers that were really produced are stored. An error never is, so a failed question is
asked again on the next run.
"""
from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Callable
from dataclasses import asdict
from pathlib import Path

from vista.evaluation.answerers import Answerer, AnswerRecord
from vista.evaluation.questions import EvalQuestion


def cache_key(provider: str, scope: str, q: EvalQuestion, prompt: str) -> str:
    raw = json.dumps([provider, scope, q.id, prompt], sort_keys=True)
    return hashlib.sha256(raw.encode()).hexdigest()[:24]


class CachedAnswerer:
    """Wraps an answerer; `scope` identifies the configuration (tools and guardrails)."""

    def __init__(
        self, inner: Answerer, directory: Path, provider: str, scope: str,
        progress: Callable[[str], None] | None = None,
    ) -> None:
        self.inner, self.provider, self.scope = inner, provider, scope
        self.directory = directory / provider.replace(":", "_").replace("/", "_")
        self.directory.mkdir(parents=True, exist_ok=True)
        self.progress = progress
        self.hits = 0
        self.misses = 0

    def _path(self, q: EvalQuestion, prompt: str) -> Path:
        return self.directory / f"{cache_key(self.provider, self.scope, q, prompt)}.json"

    def answer(self, q: EvalQuestion) -> AnswerRecord:
        from vista.evaluation.answerers import prompt_for

        path = self._path(q, prompt_for(q))
        if path.exists():
            cached = AnswerRecord(**json.loads(path.read_text(encoding="utf-8")))
            if cached.text.strip():  # an empty answer is never a real one: ask again
                self.hits += 1
                return cached
        self.misses += 1
        record = self.inner.answer(q)  # may raise: nothing is stored for a failed question
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(record)), encoding="utf-8")
        os.replace(tmp, path)
        if self.progress:
            self.progress(f"  answered {q.id} ({self.scope.split('|')[0]})")
        return record

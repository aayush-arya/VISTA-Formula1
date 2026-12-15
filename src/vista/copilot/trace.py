"""Step-by-step trace of one copilot run: arguments, results and latency for every call.

A trace can be saved to JSON and replayed: `ReplayProvider` returns the recorded model turns and
`ReplayTools` the recorded tool results, so a run can be reproduced with no model and no data.
"""
from __future__ import annotations

import json
from collections.abc import Sequence
from dataclasses import asdict, dataclass, field
from typing import Any, Literal

from vista.copilot.types import Message, ProviderResponse, ToolCall, ToolResult, ToolSpec


@dataclass(frozen=True)
class Step:
    kind: Literal["provider", "tool"]
    name: str
    arguments: dict[str, Any]
    result: dict[str, Any]
    latency_s: float
    ok: bool = True


@dataclass
class Trace:
    steps: list[Step] = field(default_factory=list)

    def add(self, step: Step) -> None:
        self.steps.append(step)

    def to_json(self) -> str:
        return json.dumps([asdict(s) for s in self.steps], indent=2, sort_keys=True)

    @classmethod
    def from_json(cls, text: str) -> Trace:
        return cls([Step(**row) for row in json.loads(text)])


def _canonical(arguments: dict[str, Any]) -> str:
    return json.dumps(arguments, sort_keys=True)


class ReplayProvider:
    """Replays the provider steps of a recorded trace, in order."""

    is_mock = True

    def __init__(self, trace: Trace) -> None:
        self.name = "replay"
        self._turns = [s for s in trace.steps if s.kind == "provider"]
        self._next = 0

    def complete(
        self, messages: Sequence[Message], tools: Sequence[ToolSpec]
    ) -> ProviderResponse:
        if self._next >= len(self._turns):
            raise RuntimeError("replay trace has no more model turns")
        result = self._turns[self._next].result
        self._next += 1
        calls = tuple(
            ToolCall(id=c["id"], name=c["name"], arguments=c["arguments"])
            for c in result.get("tool_calls", [])
        )
        return ProviderResponse(content=result.get("content", ""), tool_calls=calls)


class ReplayTools:
    """Replays recorded tool results, matched by tool name and arguments."""

    def __init__(self, trace: Trace, specs: Sequence[ToolSpec] = ()) -> None:
        self._specs = list(specs)
        self._results: dict[tuple[str, str], list[Step]] = {}
        for s in trace.steps:
            if s.kind == "tool":
                self._results.setdefault((s.name, _canonical(s.arguments)), []).append(s)

    def specs(self) -> list[ToolSpec]:
        return list(self._specs)

    def call(self, name: str, arguments: dict[str, Any]) -> ToolResult:
        queue = self._results.get((name, _canonical(arguments)))
        if not queue:
            return ToolResult(ok=False, error=f"no recorded result for {name}")
        step = queue.pop(0) if len(queue) > 1 else queue[0]
        return ToolResult(
            ok=bool(step.result.get("ok", step.ok)),
            data=dict(step.result.get("data", {})),
            error=step.result.get("error"),
        )

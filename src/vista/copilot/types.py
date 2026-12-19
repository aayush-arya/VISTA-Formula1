"""Plain, provider-neutral records for the copilot: messages, tool calls and tool results."""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Literal

Role = Literal["system", "user", "assistant", "tool"]


@dataclass(frozen=True)
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]


@dataclass(frozen=True)
class Message:
    role: Role
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = ()
    tool_call_id: str | None = None  # set on role == "tool"
    name: str | None = None  # tool name on role == "tool"


@dataclass(frozen=True)
class ToolSpec:
    """What the model is told about a tool: a name, a description and a JSON schema."""

    name: str
    description: str
    parameters: dict[str, Any]


@dataclass(frozen=True)
class ProviderResponse:
    content: str = ""
    tool_calls: tuple[ToolCall, ...] = ()


@dataclass(frozen=True)
class ToolResult:
    """Outcome of one tool call. Failures are data, not exceptions, so the model can see them."""

    ok: bool
    data: dict[str, Any] = field(default_factory=dict)
    error: str | None = None
    # Why it failed, for callers that map failures to codes: "not_found", "unavailable" or
    # "invalid". The model only ever sees `error`.
    error_kind: str | None = None

    def to_json(self) -> str:
        payload: dict[str, Any] = {"ok": self.ok, "data": self.data}
        if self.error is not None:
            payload["error"] = self.error
        return json.dumps(payload, sort_keys=True)

"""The copilot agent loop: model turns, tool calls, guardrails and a step trace.

Flow: the model may call tools for up to `max_iterations` turns. Its final text is then checked
by the guardrails. A failing draft gets `max_repairs` chances to be rewritten; if it still fails,
the agent abstains. Every provider and tool call is recorded in `last_trace` with its latency.

Events are yielded as they happen. "Token" events are the final answer split into words after it
passed the guardrails (a checked answer cannot be streamed before it is checked).
"""
from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from typing import Any, Literal

from vista.copilot.guardrails import (
    Violation,
    abstain,
    check_citations,
    check_numbers,
    extract_citations,
    retrieved_ids,
    should_abstain,
    supported_numbers,
)
from vista.copilot.provider import LLMProvider
from vista.copilot.tools import Tools
from vista.copilot.trace import Step, Trace
from vista.copilot.types import Message, ToolCall

SYSTEM_PROMPT = (
    "You are a Formula 1 race strategy assistant. Use the tools to get race state, predictions "
    "and regulation text. Use only numbers that appear in tool results or in the question; do not "
    "do your own arithmetic. Cite regulation text as [rule:ID] using ids returned by search_rules. "
    "If the tools cannot support an answer, say so."
)

# For a configuration with no tools at all (ablation A). The normal prompt tells the model to use
# tools that do not exist, and the real model then tried to call one and returned nothing.
SYSTEM_PROMPT_NO_TOOLS = (
    "You are a Formula 1 race strategy assistant. You have no tools and no access to race data. "
    "Answer from your own knowledge. If you do not know, say so instead of guessing."
)


@dataclass(frozen=True)
class AgentConfig:
    max_iterations: int = 6
    max_repairs: int = 1
    number_check: bool = True
    citation_check: bool = True
    require_evidence: bool = True  # abstain if no tool returned data


@dataclass(frozen=True)
class ChatContext:
    race_id: str
    lap: int
    driver: str | None = None

    def render(self, question: str) -> str:
        return (
            f"Question: {question}\n"
            f"Context: race_id={self.race_id} lap={self.lap} driver={self.driver or 'none'}"
        )


@dataclass(frozen=True)
class TokenEvent:
    text: str
    type: Literal["token"] = "token"


@dataclass(frozen=True)
class ToolCallEvent:
    id: str
    name: str
    arguments: dict[str, Any]
    type: Literal["tool_call"] = "tool_call"


@dataclass(frozen=True)
class ToolResultEvent:
    id: str
    name: str
    ok: bool
    data: dict[str, Any]
    error: str | None
    latency_s: float
    type: Literal["tool_result"] = "tool_result"


@dataclass(frozen=True)
class CitationEvent:
    id: str
    article: str
    title: str
    text: str
    synthetic: bool
    type: Literal["citation"] = "citation"


@dataclass(frozen=True)
class DoneEvent:
    answer: str
    stop_reason: Literal["answer", "abstained", "iteration_cap"]
    violations: list[Violation]
    iterations: int
    provider: str
    is_mock: bool
    type: Literal["done"] = "done"


Event = TokenEvent | ToolCallEvent | ToolResultEvent | CitationEvent | DoneEvent


@dataclass
class CopilotAgent:
    provider: LLMProvider
    tools: Tools
    config: AgentConfig = field(default_factory=AgentConfig)
    clock: Callable[[], float] = time.perf_counter
    last_trace: Trace = field(default_factory=Trace)

    def _violations(
        self, answer: str, results: list[dict[str, Any]], user_text: str
    ) -> list[Violation]:
        found: list[Violation] = []
        if self.config.number_check:
            found += check_numbers(answer, supported_numbers(results, user_text))
        if self.config.citation_check:
            found += check_citations(answer, retrieved_ids(results))
        return found

    def _run_tool(self, call: ToolCall) -> ToolResultEvent:
        t0 = self.clock()
        result = self.tools.call(call.name, call.arguments)
        latency = self.clock() - t0
        payload = {"ok": result.ok, "data": result.data, "error": result.error}
        self.last_trace.add(Step("tool", call.name, call.arguments, payload, latency, result.ok))
        return ToolResultEvent(call.id, call.name, result.ok, result.data, result.error, latency)

    def stream(self, question: str, context: ChatContext) -> Iterator[Event]:
        self.last_trace = Trace()
        user_text = context.render(question)
        system = SYSTEM_PROMPT if self.tools.specs() else SYSTEM_PROMPT_NO_TOOLS
        messages = [Message("system", system), Message("user", user_text)]
        results: list[dict[str, Any]] = []  # data of every successful tool call, plus errors
        evidence_calls = repairs = 0
        errors: list[str] = []
        draft = ""
        stop: Literal["answer", "abstained", "iteration_cap"] = "iteration_cap"
        violations: list[Violation] = []
        iterations = 0

        while iterations < self.config.max_iterations:
            iterations += 1
            t0 = self.clock()
            response = self.provider.complete(messages, self.tools.specs())
            latency = self.clock() - t0
            self.last_trace.add(Step(
                "provider", self.provider.name, {"n_messages": len(messages)},
                {"content": response.content,
                 "tool_calls": [{"id": c.id, "name": c.name, "arguments": c.arguments}
                                for c in response.tool_calls]},
                latency,
            ))
            if response.tool_calls:
                messages.append(Message("assistant", response.content, response.tool_calls))
                for call in response.tool_calls:
                    yield ToolCallEvent(call.id, call.name, call.arguments)
                    event = self._run_tool(call)
                    yield event
                    if event.ok:
                        evidence_calls += 1
                        results.append(event.data)
                    elif event.error:
                        results.append({"error": event.error})
                        errors.append(f"{event.name}: {event.error}")
                    payload = {"ok": event.ok, "data": event.data, "error": event.error}
                    messages.append(Message(
                        "tool", json.dumps(payload, sort_keys=True),
                        tool_call_id=call.id, name=call.name,
                    ))
                continue

            draft = response.content
            violations = self._violations(draft, results, user_text)
            if violations and repairs < self.config.max_repairs:
                repairs += 1
                listed = "; ".join(f"{v.kind} {v.value}" for v in violations)
                messages.append(Message("assistant", draft))
                messages.append(Message(
                    "user",
                    f"Your draft has unsupported items ({listed}). Rewrite it using only numbers "
                    "from tool results and only citations of retrieved ids, or say you cannot "
                    "answer.",
                ))
                continue
            stop = "answer"
            break

        if stop == "iteration_cap":
            answer = abstain([], evidence_calls, errors) + " (iteration limit reached)"
            stop_reason: Literal["answer", "abstained", "iteration_cap"] = "iteration_cap"
        elif should_abstain(violations, evidence_calls, self.config.require_evidence):
            answer, stop_reason = abstain(violations, evidence_calls, errors), "abstained"
        else:
            answer, stop_reason = draft, "answer"

        if stop_reason == "answer":
            chunks = {c["id"]: c for r in results for c in r.get("chunks", [])}
            for cid in dict.fromkeys(extract_citations(answer)):
                c = chunks.get(cid)
                if c is not None:
                    yield CitationEvent(cid, c["article"], c["title"], c["text"], c["synthetic"])
        words = answer.split(" ")
        for i, w in enumerate(words):
            yield TokenEvent(w + (" " if i < len(words) - 1 else ""))
        yield DoneEvent(
            answer, stop_reason, violations if stop_reason != "answer" else [],
            iterations, self.provider.name, self.provider.is_mock,
        )

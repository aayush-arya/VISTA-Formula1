# ADR 0008: LLM provider interface, mock and replay

Status: accepted

## Context
The copilot must be testable without a network or a paid model, runs must be reproducible, and the
core library should not depend on one vendor.

## Decision
`vista.copilot.provider.LLMProvider` is a small Protocol: given messages and tool specs it returns
text and tool calls. Three implementations exist in the repository:
- `ScriptedProvider`: fixed responses, for unit tests.
- `RuleBasedMockProvider`: picks tools from keywords and writes answers from tool results by
  template. It is not a language model and is labelled "Mock, not an LLM" everywhere it appears.
- `ReplayProvider` and `ReplayTools`: replay a recorded `Trace` (every provider and tool call with
  arguments, result and latency), so a run is reproducible without a model or data.

A real provider is a separate adapter that implements the Protocol and reads its key from an
environment variable. None is included yet; it is needed for the evaluation runs in Phase 5.

## Consequences
- Demo screens can never be mistaken for results from a real model: `is_mock` travels with every
  run and is shown in the UI.
- The first real provider is a deliberate later choice (cost, availability, licence terms).

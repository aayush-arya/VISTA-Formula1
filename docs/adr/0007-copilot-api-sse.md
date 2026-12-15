# ADR 0007: Copilot API as server-sent events

Status: accepted

## Context
The copilot produces a sequence of things: tool calls, tool results, citations and answer text. The
UI must show the tool calls and citations as they happen, and a run must be easy to test and replay.

## Decision
`POST /copilot/chat` streams server-sent events named `token`, `tool_call`, `tool_result`,
`citation` and `done`. Each `data:` line is JSON shaped like the `ChatEvent` schema in the OpenAPI
document, and the web client's types are generated from it. A run ends with exactly one `done`.

The browser reads the stream with `fetch`, not `EventSource`, because `EventSource` cannot send a
POST body.

## Consequences
- "Token" events are the final answer split into words after it passed the guardrails. A checked
  answer cannot be streamed before it is checked, so this is not model-token streaming. The UI
  does not claim otherwise.
- OpenAPI cannot describe an event stream precisely, so the event models are referenced from the
  endpoint's 200 response and the stream format is described in its text.
- Requests are limited to 500 characters and one provider name, `mock`, for now.

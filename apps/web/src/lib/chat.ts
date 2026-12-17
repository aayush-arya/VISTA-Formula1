import type { components } from "../api/schema";

type S = components["schemas"];
export type ChatEvent =
  | S["TokenEventOut"]
  | S["ToolCallEventOut"]
  | S["ToolResultEventOut"]
  | S["CitationEventOut"]
  | S["DoneEventOut"]
  | S["ErrorEventOut"];

export type CopilotInfo = S["CopilotInfo"];
/** What the chat panel knows about the provider that answers. */
export type ProviderState =
  { status: "loading" } | { status: "error" } | { status: "ready"; info: CopilotInfo };

export type ToolStep = {
  id: string;
  name: string;
  arguments: Record<string, unknown>;
  result?: S["ToolResultEventOut"];
};

export type UserMessage = { id: string; role: "user"; text: string };
export type AssistantMessage = {
  id: string;
  role: "assistant";
  text: string;
  steps: ToolStep[];
  citations: S["CitationEventOut"][];
  status: "streaming" | "done" | "error";
  done?: S["DoneEventOut"];
  error?: string;
};
export type ChatMessage = UserMessage | AssistantMessage;

export const newAssistant = (id: string): AssistantMessage => ({
  id,
  role: "assistant",
  text: "",
  steps: [],
  citations: [],
  status: "streaming",
});

const EVENT_TYPES = new Set(["token", "tool_call", "tool_result", "citation", "done", "error"]);

/** Parse one SSE `data:` payload. Returns undefined for anything that is not a known event. */
export function parseChatEvent(data: string): ChatEvent | undefined {
  try {
    const value: unknown = JSON.parse(data);
    if (typeof value === "object" && value !== null && "type" in value) {
      const type = (value as { type: unknown }).type;
      if (typeof type === "string" && EVENT_TYPES.has(type)) return value as ChatEvent;
    }
  } catch {
    // fall through: malformed payloads are ignored, not fatal
  }
  return undefined;
}

/** Fold one event into an assistant message. Pure: returns a new message. */
export function applyEvent(msg: AssistantMessage, event: ChatEvent): AssistantMessage {
  switch (event.type) {
    case "token":
      return { ...msg, text: msg.text + event.text };
    case "tool_call":
      return {
        ...msg,
        steps: [...msg.steps, { id: event.id, name: event.name, arguments: event.arguments }],
      };
    case "tool_result":
      return {
        ...msg,
        steps: msg.steps.map((s) => (s.id === event.id ? { ...s, result: event } : s)),
      };
    case "citation":
      return msg.citations.some((c) => c.id === event.id)
        ? msg
        : { ...msg, citations: [...msg.citations, event] };
    case "done":
      return { ...msg, text: event.answer, status: "done", done: event };
    case "error":
      return { ...msg, status: "error", error: event.message };
  }
}

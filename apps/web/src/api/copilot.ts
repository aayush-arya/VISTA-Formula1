import { useCallback, useEffect, useRef, useState } from "react";
import type { components } from "./schema";
import {
  applyEvent,
  newAssistant,
  parseChatEvent,
  type AssistantMessage,
  type ChatMessage,
} from "../lib/chat";
import { parseSse } from "../lib/sse";

type ChatRequest = components["schemas"]["ChatRequest"];
export type CopilotContext = { raceId: string; lap: number; driver?: string };

/** The server's own reason (for example a missing key) when it gave one, else the HTTP status. */
async function failureMessage(res: Response): Promise<string> {
  try {
    const body: unknown = await res.json();
    if (typeof body === "object" && body !== null && "detail" in body) {
      const detail = (body as { detail: unknown }).detail;
      if (typeof detail === "string" && detail !== "") return detail;
    }
  } catch {
    // not JSON: fall back to the status
  }
  return `Request failed (HTTP ${res.status})`;
}

/**
 * Chat with the copilot over server-sent events. The request body type comes from the generated
 * OpenAPI schema; the stream is read with fetch because EventSource cannot POST.
 */
export function useCopilotChat(context: CopilotContext) {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [pending, setPending] = useState(false);
  const abort = useRef<AbortController | null>(null);
  const counter = useRef(0);

  useEffect(() => () => abort.current?.abort(), []);

  const updateAssistant = useCallback(
    (id: string, f: (m: AssistantMessage) => AssistantMessage) => {
      setMessages((all) => all.map((m) => (m.id === id && m.role === "assistant" ? f(m) : m)));
    },
    [],
  );

  const send = useCallback(
    async (question: string) => {
      const text = question.trim();
      if (text.length < 2 || pending) return;
      const n = ++counter.current;
      const assistantId = `a${n}`;
      setMessages((all) => [
        ...all,
        { id: `u${n}`, role: "user", text },
        newAssistant(assistantId),
      ]);
      setPending(true);
      const controller = new AbortController();
      abort.current = controller;
      const body: ChatRequest = {
        race_id: context.raceId,
        lap: context.lap,
        driver: context.driver ?? null,
        question: text,
      };
      try {
        const res = await fetch("/api/copilot/chat", {
          method: "POST",
          headers: { "Content-Type": "application/json", Accept: "text/event-stream" },
          body: JSON.stringify(body),
          signal: controller.signal,
        });
        if (!res.ok || !res.body) throw new Error(await failureMessage(res));
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";
        let finished = false;
        for (;;) {
          const { value, done } = await reader.read();
          if (done) break;
          const parsed = parseSse(buffer + decoder.decode(value, { stream: true }));
          buffer = parsed.rest;
          for (const m of parsed.messages) {
            const event = parseChatEvent(m.data);
            if (!event) continue;
            if (event.type === "done" || event.type === "error") finished = true;
            updateAssistant(assistantId, (msg) => applyEvent(msg, event));
          }
        }
        if (!finished) throw new Error("The answer stream ended early.");
      } catch (err) {
        if (controller.signal.aborted) return;
        const message = err instanceof Error ? err.message : "Something went wrong";
        updateAssistant(assistantId, (msg) => ({ ...msg, status: "error", error: message }));
      } finally {
        if (abort.current === controller) abort.current = null;
        setPending(false);
      }
    },
    [context.raceId, context.lap, context.driver, pending, updateAssistant],
  );

  const reset = useCallback(() => {
    abort.current?.abort();
    setMessages([]);
    setPending(false);
  }, []);

  return { messages, pending, send, reset };
}

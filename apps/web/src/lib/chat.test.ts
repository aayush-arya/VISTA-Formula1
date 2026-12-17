import { applyEvent, newAssistant, parseChatEvent, type ChatEvent } from "./chat";
import { parseSse } from "./sse";

test("parseSse returns complete events and keeps the unfinished tail", () => {
  const first = parseSse('event: token\ndata: {"a":1}\n\nevent: done\ndata: {"b"');
  expect(first.messages).toEqual([{ event: "token", data: '{"a":1}' }]);
  expect(first.rest).toBe('event: done\ndata: {"b"');
  const second = parseSse(first.rest + ":2}\n\n");
  expect(second.messages).toEqual([{ event: "done", data: '{"b":2}' }]);
  expect(second.rest).toBe("");
});

test("parseSse handles CRLF, comments, multi-line data and events without data", () => {
  const { messages } = parseSse(
    ": keep-alive\r\n\r\nevent: x\r\ndata: one\r\ndata: two\r\n\r\nevent: empty\r\n\r\n",
  );
  expect(messages).toEqual([{ event: "x", data: "one\ntwo" }]);
});

test("parseChatEvent accepts known events and ignores junk", () => {
  expect(parseChatEvent('{"type":"token","text":"hi"}')).toEqual({ type: "token", text: "hi" });
  expect(parseChatEvent('{"type":"mystery"}')).toBeUndefined();
  expect(parseChatEvent("not json")).toBeUndefined();
  expect(parseChatEvent("42")).toBeUndefined();
});

const result = {
  type: "tool_result",
  id: "1",
  name: "get_race_state",
  ok: true,
  data: { lap: 10 },
  error: null,
  latency_s: 0.01,
} as const;

test("applyEvent builds a message from the event sequence", () => {
  const events: ChatEvent[] = [
    { type: "tool_call", id: "1", name: "get_race_state", arguments: { lap: 10 } },
    result,
    {
      type: "citation",
      id: "2099:D5.2",
      article: "D5",
      title: "Safety",
      text: "No overtaking.",
      synthetic: true,
    },
    {
      type: "citation",
      id: "2099:D5.2",
      article: "D5",
      title: "Safety",
      text: "No overtaking.",
      synthetic: true,
    },
    { type: "token", text: "Hello " },
    { type: "token", text: "world" },
  ];
  const msg = events.reduce(applyEvent, newAssistant("a1"));
  expect(msg.steps).toHaveLength(1);
  expect(msg.steps[0]?.result?.ok).toBe(true);
  expect(msg.citations).toHaveLength(1); // duplicates are collapsed
  expect(msg.text).toBe("Hello world");
  expect(msg.status).toBe("streaming");
});

test("done replaces the text with the checked answer and finishes the message", () => {
  const done: ChatEvent = {
    type: "done",
    answer: "Final.",
    stop_reason: "answer",
    violations: [],
    iterations: 2,
    provider: "mock-rule-based",
    is_mock: true,
  };
  const msg = applyEvent({ ...newAssistant("a"), text: "draft" }, done);
  expect(msg.text).toBe("Final.");
  expect(msg.status).toBe("done");
  expect(msg.done?.is_mock).toBe(true);
});

test("an error event ends the message as an error and keeps what was already shown", () => {
  const withStep = applyEvent(newAssistant("a"), {
    type: "tool_call",
    id: "c1",
    name: "get_race_state",
    arguments: {},
  });
  const msg = applyEvent(withStep, { type: "error", kind: "provider", message: "Key not valid" });
  expect(msg.status).toBe("error");
  expect(msg.error).toBe("Key not valid");
  expect(msg.steps).toHaveLength(1);
});

test("error is a known event type", () => {
  expect(parseChatEvent('{"type":"error","kind":"quota","message":"x"}')?.type).toBe("error");
});

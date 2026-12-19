import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { t } from "../i18n";
import type { CopilotInfo, ProviderState } from "../lib/chat";
import { ChatPanel } from "./ChatPanel";

const INFO: CopilotInfo = {
  provider: "mock",
  model: null,
  is_mock: true,
  available: true,
  detail: null,
  sends_prompts_off_device: false,
};
const MOCK: ProviderState = { status: "ready", info: INFO };
const LIVE: ProviderState = {
  status: "ready",
  info: {
    ...INFO,
    provider: "gemini",
    model: "gemini-3.5-flash-lite",
    is_mock: false,
    sends_prompts_off_device: true,
  },
};
const UNAVAILABLE: ProviderState = {
  status: "ready",
  info: {
    ...INFO,
    provider: "gemini",
    is_mock: false,
    available: false,
    detail: "GEMINI_API_KEY is not set.",
    sends_prompts_off_device: true,
  },
};

// Hand-written SSE fixtures shaped like the API's events. The text and rule are SYNTHETIC.
const sse = (event: string, data: object) =>
  `event: ${event}\ndata: ${JSON.stringify({ type: event, ...data })}\n\n`;

const RULE = "2099:D5.2";
const OK_STREAM = [
  sse("tool_call", { id: "call-1", name: "get_race_state", arguments: { race_id: "R", lap: 10 } }),
  sse("tool_result", {
    id: "call-1",
    name: "get_race_state",
    ok: true,
    data: { lap: 10 },
    error: null,
    latency_s: 0.012,
  }),
  sse("citation", {
    id: RULE,
    article: "D5",
    title: "Safety vehicle (synthetic example)",
    text: "SYNTHETIC EXAMPLE: Cars may not overtake.",
    synthetic: true,
  }),
  sse("token", { text: "Not allowed " }),
  sse("token", { text: `[rule:${RULE}].` }),
  sse("done", {
    answer: `Not allowed [rule:${RULE}].`,
    stop_reason: "answer",
    violations: [],
    iterations: 2,
    provider: "mock-rule-based",
    is_mock: true,
  }),
].join("");

/** A fetch that streams `text` in small chunks, so events are split across reads. */
function streamingFetch(text: string, status = 200) {
  const encoder = new TextEncoder();
  return vi.fn(async () => {
    const chunks = text.match(/[\s\S]{1,37}/g) ?? [];
    const body = new ReadableStream<Uint8Array>({
      start(controller) {
        for (const c of chunks) controller.enqueue(encoder.encode(c));
        controller.close();
      },
    });
    return new Response(body, { status });
  });
}

const ask = (text: string) => {
  fireEvent.change(screen.getByLabelText(t("chat.ask")), { target: { value: text } });
  fireEvent.click(screen.getByRole("button", { name: t("chat.send") }));
};

afterEach(() => vi.unstubAllGlobals());

test("the panel says it is a mock and offers suggested questions", () => {
  render(<ChatPanel raceId="R" lap={10} driver="BRV" provider={MOCK} />);
  expect(screen.getByText(t("chat.mockBadge"))).toBeInTheDocument();
  expect(screen.getByText(t("chat.mockNote"))).toBeInTheDocument();
  expect(screen.getByText(t("chat.emptyTitle"))).toBeInTheDocument();
  expect(screen.getByText("Grounded on lap 10 and driver BRV")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: t("chat.suggest3") })).toBeInTheDocument();
  expect(screen.getByRole("button", { name: t("chat.suggest4") })).toBeInTheDocument();
});

test("a streamed answer shows its tool call, a working citation and the provider line", async () => {
  const fetchMock = streamingFetch(OK_STREAM);
  vi.stubGlobal("fetch", fetchMock);
  render(<ChatPanel raceId="R" lap={10} driver="BRV" provider={MOCK} />);
  ask("Can cars overtake behind the safety car?");

  const chip = await screen.findByRole("button", { name: new RegExp(`Rule ${RULE}`) });
  expect(screen.getByText("get_race_state")).toBeInTheDocument();
  expect(screen.getByText("12 ms")).toBeInTheDocument();
  expect(screen.getByText(/Not allowed/)).toBeInTheDocument();
  expect(
    screen.getByText(/mock-rule-based · 2 model turns · Mock, not an LLM/),
  ).toBeInTheDocument();

  expect(chip).toHaveAttribute("aria-expanded", "false");
  fireEvent.click(chip);
  const region = await screen.findByRole("region", { name: `Rule ${RULE}` });
  expect(within(region).getByText(t("citation.synthetic"))).toBeInTheDocument();
  expect(within(region).getByText(/Cars may not overtake/)).toBeInTheDocument();

  const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
  expect(JSON.parse(String(init.body))).toEqual({
    race_id: "R",
    lap: 10,
    driver: "BRV",
    question: "Can cars overtake behind the safety car?",
  });
});

test("a suggestion click sends that question", async () => {
  const fetchMock = streamingFetch(OK_STREAM);
  vi.stubGlobal("fetch", fetchMock);
  render(<ChatPanel raceId="R" lap={3} provider={MOCK} />);
  fireEvent.click(screen.getByRole("button", { name: t("chat.suggest1") }));
  await screen.findByText(/Not allowed/);
  const [, init] = fetchMock.mock.calls[0] as unknown as [string, RequestInit];
  expect(JSON.parse(String(init.body))).toMatchObject({ lap: 3, driver: null });
});

test("an abstained answer is marked as withheld", async () => {
  const stream = sse("done", {
    answer: "I can't give a supported answer to that.",
    stop_reason: "abstained",
    violations: [{ kind: "number", value: "9.9", reason: "unsupported" }],
    iterations: 3,
    provider: "mock-rule-based",
    is_mock: true,
  });
  vi.stubGlobal("fetch", streamingFetch(stream));
  render(<ChatPanel raceId="R" lap={1} provider={MOCK} />);
  ask("What is it?");
  expect(await screen.findByText(t("chat.abstained"))).toBeInTheDocument();
  expect(screen.getByText(/can't give a supported answer/)).toBeInTheDocument();
});

test("an HTTP error becomes a visible, retryable error state", async () => {
  vi.stubGlobal("fetch", streamingFetch("", 500));
  render(<ChatPanel raceId="R" lap={1} provider={MOCK} />);
  ask("Hello there");
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(t("chat.error"));
  expect(alert).toHaveTextContent("HTTP 500");
  await waitFor(() => expect(screen.getByLabelText(t("chat.ask"))).not.toBeDisabled());
});

test("a stream that ends before done is reported, not left hanging", async () => {
  vi.stubGlobal("fetch", streamingFetch(sse("token", { text: "partial" })));
  render(<ChatPanel raceId="R" lap={1} provider={MOCK} />);
  ask("Hello there");
  expect(await screen.findByRole("alert")).toHaveTextContent("ended early");
});

test("send needs a real question, and clearing resets the conversation", async () => {
  vi.stubGlobal("fetch", streamingFetch(OK_STREAM));
  render(<ChatPanel raceId="R" lap={1} provider={MOCK} />);
  const send = screen.getByRole("button", { name: t("chat.send") });
  expect(send).toBeDisabled();
  fireEvent.change(screen.getByLabelText(t("chat.ask")), { target: { value: "x" } });
  expect(send).toBeDisabled();
  ask("A real question");
  await screen.findByText(/Not allowed/);
  fireEvent.click(screen.getByRole("button", { name: t("chat.reset") }));
  expect(screen.getByText(t("chat.emptyTitle"))).toBeInTheDocument();
});

test("a live model is named, and the panel says where the prompts go", () => {
  render(<ChatPanel raceId="R" lap={1} provider={LIVE} />);
  expect(screen.getByText("gemini-3.5-flash-lite")).toBeInTheDocument();
  expect(screen.getByText(/sent to Google/)).toBeInTheDocument();
  expect(screen.queryByText(t("chat.mockBadge"))).not.toBeInTheDocument();
});

test("an unconfigured live model shows the reason and blocks sending", () => {
  const fetchMock = streamingFetch(OK_STREAM);
  vi.stubGlobal("fetch", fetchMock);
  render(<ChatPanel raceId="R" lap={1} provider={UNAVAILABLE} />);
  expect(screen.getByText(t("chat.unavailable"))).toBeInTheDocument();
  expect(screen.getByText(/GEMINI_API_KEY is not set/)).toBeInTheDocument();
  expect(screen.getByLabelText(t("chat.ask"))).toBeDisabled();
  expect(screen.getByRole("button", { name: t("chat.suggest1") })).toBeDisabled();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("while the provider is unknown the panel says so and does not claim a mock", () => {
  const { rerender } = render(<ChatPanel raceId="R" lap={1} provider={{ status: "loading" }} />);
  expect(screen.getByText(t("chat.checking"))).toBeInTheDocument();
  expect(screen.queryByText(t("chat.mockBadge"))).not.toBeInTheDocument();
  rerender(<ChatPanel raceId="R" lap={1} provider={{ status: "error" }} />);
  expect(screen.getByText(t("chat.unknown"))).toBeInTheDocument();
});

test("a provider error event becomes a visible error and keeps the tool steps", async () => {
  const stream =
    sse("tool_call", { id: "c1", name: "get_race_state", arguments: { lap: 1 } }) +
    sse("error", { kind: "quota", message: "Daily free quota reached. Try again after midnight." });
  vi.stubGlobal("fetch", streamingFetch(stream));
  render(<ChatPanel raceId="R" lap={1} provider={LIVE} />);
  ask("Hello there");
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(t("chat.error"));
  expect(alert).toHaveTextContent("Daily free quota reached");
  expect(screen.getByText("get_race_state")).toBeInTheDocument();
  await waitFor(() => expect(screen.getByLabelText(t("chat.ask"))).not.toBeDisabled());
});

test("the server's own reason is shown when a request is refused", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn(async () => new Response(JSON.stringify({ detail: "Key is not set." }), { status: 503 })),
  );
  render(<ChatPanel raceId="R" lap={1} provider={LIVE} />);
  ask("Hello there");
  expect(await screen.findByRole("alert")).toHaveTextContent("Key is not set.");
});

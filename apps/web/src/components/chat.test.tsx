import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, vi } from "vitest";
import { t } from "../i18n";
import { ChatPanel } from "./ChatPanel";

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
  render(<ChatPanel raceId="R" lap={10} driver="BRV" />);
  expect(screen.getByText(t("chat.mockBadge"))).toBeInTheDocument();
  expect(screen.getByText(t("chat.mockNote"))).toBeInTheDocument();
  expect(screen.getByText(t("chat.emptyTitle"))).toBeInTheDocument();
  expect(screen.getByText("Grounded on lap 10 and driver BRV")).toBeInTheDocument();
  expect(screen.getByRole("button", { name: t("chat.suggest3") })).toBeInTheDocument();
});

test("a streamed answer shows its tool call, a working citation and the provider line", async () => {
  const fetchMock = streamingFetch(OK_STREAM);
  vi.stubGlobal("fetch", fetchMock);
  render(<ChatPanel raceId="R" lap={10} driver="BRV" />);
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
    provider: "mock",
  });
});

test("a suggestion click sends that question", async () => {
  const fetchMock = streamingFetch(OK_STREAM);
  vi.stubGlobal("fetch", fetchMock);
  render(<ChatPanel raceId="R" lap={3} />);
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
  render(<ChatPanel raceId="R" lap={1} />);
  ask("What is it?");
  expect(await screen.findByText(t("chat.abstained"))).toBeInTheDocument();
  expect(screen.getByText(/can't give a supported answer/)).toBeInTheDocument();
});

test("an HTTP error becomes a visible, retryable error state", async () => {
  vi.stubGlobal("fetch", streamingFetch("", 500));
  render(<ChatPanel raceId="R" lap={1} />);
  ask("Hello there");
  const alert = await screen.findByRole("alert");
  expect(alert).toHaveTextContent(t("chat.error"));
  expect(alert).toHaveTextContent("HTTP 500");
  await waitFor(() => expect(screen.getByLabelText(t("chat.ask"))).not.toBeDisabled());
});

test("a stream that ends before done is reported, not left hanging", async () => {
  vi.stubGlobal("fetch", streamingFetch(sse("token", { text: "partial" })));
  render(<ChatPanel raceId="R" lap={1} />);
  ask("Hello there");
  expect(await screen.findByRole("alert")).toHaveTextContent("ended early");
});

test("send needs a real question, and clearing resets the conversation", async () => {
  vi.stubGlobal("fetch", streamingFetch(OK_STREAM));
  render(<ChatPanel raceId="R" lap={1} />);
  const send = screen.getByRole("button", { name: t("chat.send") });
  expect(send).toBeDisabled();
  fireEvent.change(screen.getByLabelText(t("chat.ask")), { target: { value: "x" } });
  expect(send).toBeDisabled();
  ask("A real question");
  await screen.findByText(/Not allowed/);
  fireEvent.click(screen.getByRole("button", { name: t("chat.reset") }));
  expect(screen.getByText(t("chat.emptyTitle"))).toBeInTheDocument();
});

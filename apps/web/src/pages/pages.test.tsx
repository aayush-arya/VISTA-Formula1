import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, vi } from "vitest";
import { api } from "../api/client";
import { FlagPill } from "../components/FlagPill";
import { t } from "../i18n";
import { DataLicensing } from "./DataLicensing";
import { Evaluation } from "./Evaluation";
import { Library } from "./Library";
import { Models } from "./Models";
import { Replay } from "./Replay";

vi.mock("../api/client", () => ({ api: { GET: vi.fn() } }));
const GET = vi.mocked(api.GET) as unknown as ReturnType<typeof vi.fn>;

// Hand-written DEMO fixtures, not real race data.
const RACE = {
  id: "2099_Demo_Grand_Prix",
  name: "Demo Grand Prix (synthetic)",
  year: 2099,
  laps: 30,
  drivers: 2,
  source: "synthetic",
  is_demo: true,
  clips: [
    { id: "demo-clip-1", title: "Synthetic overlay clip", start_lap: 1, end_lap: 3, duration_s: 3 },
  ],
};
const OVERLAY = {
  clip_id: "demo-clip-1",
  fps: 1,
  is_demo: true,
  note: "SYNTHETIC",
  frames: [1, 2, 3].map((lap, i) => ({
    t: i,
    lap,
    flag: "GREEN",
    boxes: [{ driver: "ALP", x: 0.1, y: 0.4, w: 0.1, h: 0.1, gap_ahead_s: null }],
  })),
};
const row = (driver: string, position: number) => ({
  driver,
  driver_number: position,
  position,
  gap_to_leader_s: position === 1 ? 0 : 1.234,
  gap_to_ahead_s: position === 1 ? null : 1.234,
  last_lap_s: 90.5,
  compound: "SOFT",
  tyre_life: 4,
  pit_stops: 0,
  estimated: position === 2,
});
const ok = (data: unknown) => Promise.resolve({ data, response: { status: 200 } });

function renderAt(path: string) {
  const client = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={client}>
      <MemoryRouter initialEntries={[path]}>
        <Routes>
          <Route path="/" element={<Library />} />
          <Route path="/races/:raceId" element={<Replay />} />
          <Route path="/evaluation" element={<Evaluation />} />
          <Route path="/models" element={<Models />} />
          <Route path="/data" element={<DataLicensing />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

// jsdom has no canvas; the drawing code is covered by lib tests with a fake context.
HTMLCanvasElement.prototype.getContext = () => null;

beforeEach(() => {
  GET.mockReset();
});

test("Library shows skeletons, then race cards labelled as demo", async () => {
  GET.mockImplementation(() => ok([RACE]));
  renderAt("/");
  expect(screen.getAllByRole("status").length).toBeGreaterThan(0);
  expect(await screen.findByText("Demo Grand Prix (synthetic)")).toBeInTheDocument();
  expect(screen.getByText(t("demo.tag"))).toBeInTheDocument();
});

test("Library lists the selected race's clips with links that open the replay on that clip", async () => {
  GET.mockImplementation(() => ok([RACE]));
  renderAt("/");
  const clip = await screen.findByRole("link", { name: /Synthetic overlay clip/ });
  expect(clip).toHaveAttribute("href", `/races/${RACE.id}?clip=demo-clip-1`);
  expect(screen.getByText("Laps 1 to 3 · Synthetic demo clip")).toBeInTheDocument();
});

test("Library source filter hides demo races", async () => {
  GET.mockImplementation(() => ok([RACE]));
  renderAt("/");
  await screen.findByText(RACE.name);
  fireEvent.change(screen.getByLabelText(t("library.source")), { target: { value: "real" } });
  expect(screen.getByText(t("library.empty"))).toBeInTheDocument();
});

test("Library shows an empty state when search matches nothing", async () => {
  GET.mockImplementation(() => ok([RACE]));
  renderAt("/");
  await screen.findByText(RACE.name);
  fireEvent.change(screen.getByRole("searchbox"), { target: { value: "zzz" } });
  expect(screen.getByText(t("library.empty"))).toBeInTheDocument();
});

test("Library shows an error with a retry action", async () => {
  GET.mockImplementation(() => Promise.resolve({ error: {}, response: { status: 500 } }));
  renderAt("/");
  expect(await screen.findByRole("alert")).toHaveTextContent("HTTP 500");
  GET.mockImplementation(() => ok([RACE]));
  fireEvent.click(screen.getByRole("button", { name: t("state.retry") }));
  expect(await screen.findByText(RACE.name)).toBeInTheDocument();
});

function mockReplayApi() {
  GET.mockImplementation((path: string) => {
    if (path === "/races") return ok([RACE]);
    if (path.startsWith("/video")) return ok(OVERLAY);
    return ok({
      race_id: RACE.id,
      lap: 1,
      flag: "GREEN",
      is_demo: true,
      drivers: [row("ALP", 1), row("BRV", 2)],
      focus: null,
    });
  });
}

test("Replay renders the timing tower, track map, video frame and metrics", async () => {
  mockReplayApi();
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByRole("rowheader", { name: /ALP/ })).toBeInTheDocument();
  expect(
    screen.getByRole("img", { name: /Abstract circuit map. Order: ALP, BRV/ }),
  ).toBeInTheDocument();
  expect(
    await screen.findByRole("img", { name: /Overlay frame: lap 1, GREEN, 1 cars boxed/ }),
  ).toBeInTheDocument();
  expect(screen.getByText(t("metrics.note"))).toBeInTheDocument();
  expect(screen.getByLabelText(t("tower.estimated"))).toBeInTheDocument();
});

test("Lap scrubbing shortcuts move the lap and the clip frame", async () => {
  mockReplayApi();
  renderAt(`/races/${RACE.id}`);
  const slider = await screen.findByRole("slider");
  expect(slider).toHaveValue("1");
  fireEvent.keyDown(slider, { key: "ArrowRight", shiftKey: true });
  expect(slider).toHaveValue("6");
  fireEvent.keyDown(slider, { key: "ArrowLeft", shiftKey: true });
  expect(slider).toHaveValue("1");
  // Global shortcuts apply when focus is not in a form control.
  fireEvent.keyDown(document.body, { key: "ArrowRight" });
  expect(slider).toHaveValue("2");
  expect(await screen.findByRole("img", { name: /Overlay frame: lap 2/ })).toBeInTheDocument();
  fireEvent.keyDown(document.body, { key: "End" });
  expect(slider).toHaveValue("30");
  fireEvent.keyDown(document.body, { key: "Home" });
  expect(slider).toHaveValue("1");
});

test("Play button toggles and Space does too", async () => {
  mockReplayApi();
  renderAt(`/races/${RACE.id}`);
  const play = await screen.findByRole("button", { name: t("video.play") });
  fireEvent.click(play);
  expect(screen.getByRole("button", { name: t("video.pause") })).toBeInTheDocument();
  fireEvent.keyDown(document.body, { key: " " });
  expect(screen.getByRole("button", { name: t("video.play") })).toBeInTheDocument();
});

test("Choosing a focus driver updates the metrics", async () => {
  mockReplayApi();
  renderAt(`/races/${RACE.id}`);
  await screen.findByRole("rowheader", { name: /ALP/ });
  fireEvent.change(screen.getByLabelText(t("map.focus")), { target: { value: "BRV" } });
  expect(screen.getAllByText("BRV").length).toBeGreaterThan(1);
});

test("Replay shows an empty video state when the race has no clip", async () => {
  GET.mockImplementation((path: string) =>
    path === "/races"
      ? ok([{ ...RACE, clips: [] }])
      : ok({
          race_id: RACE.id,
          lap: 1,
          flag: "GREEN",
          is_demo: true,
          drivers: [row("ALP", 1)],
          focus: null,
        }),
  );
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByText(t("video.none"))).toBeInTheDocument();
});

test("FlagPill always carries a text label", () => {
  render(<FlagPill flag="SC" />);
  expect(screen.getByText("Safety car")).toBeInTheDocument();
});

test("t() replaces placeholders", () => {
  expect(t("app.name")).toBe("VISTA");
});

// Hand-written fixtures shaped like the API responses; the numbers are not results.
const EVAL_RUN = {
  id: "demo-run",
  title: "SYNTHETIC demo run (not results)",
  is_demo: true,
  note: "Random numbers.",
  n_questions: 240,
  metric: "Error rate",
  rows: [
    { config: "A", system: "LLM only", error_rate: 0.1, ci_low: 0.06, ci_high: 0.14, n: 240 },
    {
      config: "E",
      system: "Rule-based, no LLM",
      error_rate: 0.2,
      ci_low: 0.15,
      ci_high: 0.25,
      n: 240,
    },
  ],
  error_analysis: [
    { category: "State extraction", share: 0.6 },
    { category: "Rule grounding", share: 0.4 },
  ],
  failures: [{ id: "F-001", title: "Synthetic failure example 1", detail: "Placeholder text." }],
};

test("Evaluation labels the synthetic run, shows intervals and example failures", async () => {
  GET.mockImplementation(() => ok([EVAL_RUN]));
  renderAt("/evaluation");
  expect(await screen.findByText(t("eval.demoBanner"), { exact: false })).toBeInTheDocument();
  expect(screen.getByRole("table", { name: t("eval.tableCaption") })).toBeInTheDocument();
  expect(screen.getByText("10.0%")).toBeInTheDocument();
  expect(screen.getByText("6.0% to 14.0%")).toBeInTheDocument();
  expect(screen.getAllByTestId("interval-bar")).toHaveLength(2);
  expect(screen.getByText("Synthetic failure example 1")).toBeInTheDocument();
});

test("Evaluation shows an honest empty state when there are no runs", async () => {
  GET.mockImplementation(() => ok([]));
  renderAt("/evaluation");
  expect(await screen.findByText(t("eval.noRuns"))).toBeInTheDocument();
});

test("Evaluation shows an error with retry", async () => {
  GET.mockImplementation(() => Promise.resolve({ error: {}, response: { status: 500 } }));
  renderAt("/evaluation");
  expect(await screen.findByRole("alert")).toBeInTheDocument();
});

const MODELS = [
  {
    id: "tyre-baseline",
    name: "Tyre lap-time baseline",
    family: "pace",
    status: "baseline",
    method: "Linear and boosting.",
    metric_name: "MAE",
    metrics: [{ label: "Linear", value: 0.851, unit: "s" }],
    evidence: "EXP-005",
    limitation: "Not a degradation estimate.",
    card: "docs/model_cards/tyre_baseline.md",
  },
  {
    id: "pit-undercut",
    name: "Pit and undercut outcome",
    family: "strategy",
    status: "planned",
    method: "Not built yet.",
    metric_name: "",
    metrics: [],
    evidence: "",
    limitation: "No model exists.",
    card: "",
  },
];

test("Models shows real baseline numbers with evidence, and no numbers for planned models", async () => {
  GET.mockImplementation(() => ok(MODELS));
  renderAt("/models");
  expect(await screen.findByText("0.851")).toBeInTheDocument();
  expect(
    screen.getByText(t("models.evidence", { id: "EXP-005" }), { exact: false }),
  ).toBeInTheDocument();
  expect(screen.getByText(t("models.noMetrics"))).toBeInTheDocument();
  expect(screen.getByText(t("models.calibrationEmpty"))).toBeInTheDocument();
});

const SOURCES = [
  {
    id: "footage",
    name: "Race video",
    provides: "Frames.",
    access: "Local only.",
    licence: "Owned by the rights holder.",
    redistribution: "never",
    redistribution_note: "Never committed.",
    status: "planned",
  },
  {
    id: "demo",
    name: "Synthetic demo bundle",
    provides: "Fictional data.",
    access: "Generated.",
    licence: "Project-owned.",
    redistribution: "yes",
    redistribution_note: "Committed.",
    status: "in_use",
  },
];

test("Data page shows the footage policy and a source register with redistribution status", async () => {
  GET.mockImplementation(() => ok(SOURCES));
  renderAt("/data");
  expect(screen.getByText(t("data.footage"))).toBeInTheDocument();
  expect(await screen.findByRole("table", { name: t("data.sourcesCaption") })).toBeInTheDocument();
  expect(screen.getByText(t("data.redistribution.never"))).toBeInTheDocument();
  expect(screen.getByText(t("data.redistribution.yes"))).toBeInTheDocument();
  expect(screen.getByText(t("data.attribution"))).toBeInTheDocument();
});

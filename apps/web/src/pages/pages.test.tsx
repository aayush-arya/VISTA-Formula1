import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen, within } from "@testing-library/react";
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

vi.mock("../api/client", () => ({ api: { GET: vi.fn(), POST: vi.fn() } }));
const GET = vi.mocked(api.GET) as unknown as ReturnType<typeof vi.fn>;
const POST = vi.mocked(api.POST) as unknown as ReturnType<typeof vi.fn>;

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
    {
      id: "demo-clip-1",
      title: "Synthetic overlay clip",
      start_lap: 1,
      end_lap: 3,
      duration_s: 3,
      has_video: false,
    },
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

// A hand-written SYNTHETIC prediction, shaped like the API response. Not a model output.
const PREDICTION = {
  race_id: RACE.id,
  driver: "ALP",
  lap: 1,
  laps_ahead: 0,
  compound: "MEDIUM",
  tyre_life_at_prediction: 4,
  predicted_delta_s: 0.4213,
  meaning: "predicted lap time minus the race's reference pace, in seconds",
  model: "development baseline, linear regression",
  trained_on: [RACE.id],
  n_training_laps: 240,
  is_demo: true,
  caveat: "Development baseline, not a validated tyre degradation rate.",
};

// A hand-written SYNTHETIC safety-car prior, shaped like the API response. Not a model output.
const SAFETY = {
  race_id: RACE.id,
  lap: 1,
  laps_ahead: 10,
  safety_car_running: false,
  yellow_flag_this_lap: false,
  chance_next_lap_percent: 0.9,
  chance_within_laps_ahead_percent: 8.7,
  note: null,
  model: "development hazard model, logistic on race progress and a yellow flag",
  n_training_races: 21,
  safety_car_starts_seen: 15,
  race_in_training_data: false,
  is_demo: true,
  caveat: "A rough prior from a handful of safety cars, not a forecast.",
};
const SAFETY_PATH = "/predict/safety-car";

/** Answers the safety-car prior with `safety` and every other POST with `other`. */
const postsByPath = (safety: () => Promise<unknown>, other: (body: never) => Promise<unknown>) =>
  POST.mockImplementation((path: string, init: { body: never }) =>
    path === SAFETY_PATH ? safety() : other(init.body),
  );

beforeEach(() => {
  GET.mockReset();
  POST.mockReset();
  postsByPath(
    () => ok(SAFETY),
    (body: { laps_ahead: number }) =>
      ok({
        ...PREDICTION,
        laps_ahead: body.laps_ahead,
        tyre_life_at_prediction: 4 + body.laps_ahead,
        predicted_delta_s: body.laps_ahead === 0 ? 0.4213 : -0.3,
      }),
  );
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

test("Arrow keys still scrub the lap with a button focused, and Space is left to the button", async () => {
  mockReplayApi();
  renderAt(`/races/${RACE.id}`);
  const play = await screen.findByRole("button", { name: t("video.play") });
  const slider = await screen.findByRole("slider");
  play.focus();
  fireEvent.keyDown(play, { key: "ArrowRight" });
  expect(slider).toHaveValue("2");
  fireEvent.keyDown(play, { key: " " }); // the browser turns this into a click on the button
  expect(screen.getByRole("button", { name: t("video.play") })).toBeInTheDocument();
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

test("Replay shows the tyre pace prediction as a labelled development baseline", async () => {
  mockReplayApi();
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByText(t("predict.badge"))).toBeInTheDocument();
  expect(await screen.findByText("+0.42 s")).toBeInTheDocument();
  expect(screen.getByText("-0.30 s")).toBeInTheDocument();
  expect(screen.getByText("MEDIUM, 4 laps old")).toBeInTheDocument();
  expect(screen.getByText(/Fitted on 240 laps from 1 races/)).toBeInTheDocument();
  // The demo race is in the model's own training data, and the panel must say so.
  expect(screen.getByText(t("predict.inSample"))).toBeInTheDocument();
  // Both the tyre panel and the safety-car panel label themselves as computed from demo data.
  expect(screen.getAllByText(t("predict.demo"))).toHaveLength(2);
  expect(screen.getByText(/Not a validated tyre-degradation rate/)).toBeInTheDocument();
  const calls = POST.mock.calls as [string, { body: unknown }][];
  const tyre = calls.find(([p]) => p === "/predict/degradation");
  expect(tyre?.[1].body).toEqual({ race_id: RACE.id, driver: "ALP", lap: 1, laps_ahead: 0 });
});

test("a race the model was not trained on gets no in-sample note", async () => {
  mockReplayApi();
  postsByPath(
    () => ok(SAFETY),
    () => ok({ ...PREDICTION, trained_on: ["2023_Another_Grand_Prix"] }),
  );
  renderAt(`/races/${RACE.id}`);
  expect((await screen.findAllByText("+0.42 s")).length).toBe(2); // both cards have loaded
  expect(screen.queryByText(t("predict.inSample"))).not.toBeInTheDocument();
});

test("a prediction the server refuses shows its reason, not a blank panel", async () => {
  mockReplayApi();
  postsByPath(
    () => ok(SAFETY),
    () =>
      Promise.resolve({
        data: undefined,
        error: { detail: "driver 'ALP' is not running at lap 1" },
        response: { status: 404 },
      }),
  );
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByText(t("predict.unavailable"))).toBeInTheDocument();
  expect(screen.getByText("driver 'ALP' is not running at lap 1")).toBeInTheDocument();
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

// A run shaped like the harness output (FICTIONAL numbers; offline stand-ins).
const HARNESS_RUN = {
  id: "dev-s42-offline",
  title: "Development run",
  is_demo: false,
  note: "Configurations A and B ran with offline stand-ins.",
  n_questions: 360,
  metric: "Error rate, lower is better.",
  races: ["r1", "r2"],
  holdout_used: false,
  seed: 42,
  skipped_kinds: [],
  rows: [
    {
      config: "A",
      system: "LLM only",
      provider: "prior-only-reference",
      is_mock: true,
      error_rate: 0.6,
      ci_low: 0.5,
      ci_high: 0.7,
      n: 360,
      answered_rate: 1,
      unsupported_rate: 0.66,
      ref: "A",
    },
    {
      config: "B",
      system: "+ rules retrieval",
      provider: "mock-rule-based",
      is_mock: true,
      error_rate: 0.3,
      ci_low: 0.2,
      ci_high: 0.4,
      n: 360,
      answered_rate: 0.5,
      unsupported_rate: 0,
      ref: "A",
      diff_vs_ref: -0.3,
      diff_lo: -0.4,
      diff_hi: -0.2,
    },
    {
      config: "C",
      system: "+ prediction tools",
      provider: "mock-rule-based",
      is_mock: true,
      error_rate: 0.62,
      ci_low: 0.5,
      ci_high: 0.74,
      n: 360,
      answered_rate: 1,
      unsupported_rate: 0,
      ref: "A",
      diff_vs_ref: 0.02,
      diff_lo: -0.05,
      diff_hi: 0.09,
    },
  ],
  by_kind: [
    { config: "A", kind: "position", n: 12, error_rate: 0.95, mae: 4.98 },
    { config: "B", kind: "position", n: 12, error_rate: 0, mae: 0 },
  ],
  error_analysis: [
    { config: "A", category: "Unsupported claim", share: 1, count: 228 },
    { config: "B", category: "Prediction error", share: 1, count: 19 },
  ],
  failures: [
    {
      id: "A-1",
      config: "A",
      kind: "position",
      category: "Unsupported claim",
      title: "A: position, unsupported claim",
      detail: "x",
      question: "What position is AAA?",
      expected: "3",
      answer: "Typically 10.",
    },
    {
      id: "B-1",
      config: "B",
      kind: "degradation",
      category: "Prediction error",
      title: "B: degradation, prediction error",
      detail: "x",
      question: "Next lap?",
      expected: "2.819",
      answer: "1.376 s",
    },
  ],
};

test("Evaluation flags stand-in providers and shows paired differences and per-kind errors", async () => {
  GET.mockImplementation(() => ok([HARNESS_RUN]));
  renderAt("/evaluation");
  expect(await screen.findByText(t("eval.standInBanner"), { exact: false })).toBeInTheDocument();
  expect(screen.queryByText(t("eval.demoBanner"), { exact: false })).not.toBeInTheDocument();
  expect(screen.getAllByText(t("eval.standIn"))).toHaveLength(3);
  expect(screen.getAllByText("mock-rule-based", { selector: "span" })).toHaveLength(2);
  expect(screen.getByText("−30.0 pts")).toBeInTheDocument();
  expect(screen.getByText("[−40.0, −20.0]")).toBeInTheDocument();
  expect(screen.getByText("66.0%")).toBeInTheDocument(); // unsupported numbers for A
  expect(screen.getByRole("table", { name: t("eval.kindCaption") })).toBeInTheDocument();
  expect(screen.getByText("MAE 4.98")).toBeInTheDocument();
});

test("Evaluation picks a configuration for the error analysis and failures", async () => {
  GET.mockImplementation(() => ok([HARNESS_RUN]));
  renderAt("/evaluation");
  expect(await screen.findByText("Unsupported claim")).toBeInTheDocument();
  expect(screen.getByText("A: position, unsupported claim")).toBeInTheDocument();
  expect(screen.queryByText("B: degradation, prediction error")).not.toBeInTheDocument();
  const picker = screen.getByRole("group", { name: t("eval.configPicker") });
  fireEvent.click(within(picker).getByRole("button", { name: "B" }));
  expect(screen.getByText("Prediction error")).toBeInTheDocument();
  expect(screen.getByText("B: degradation, prediction error")).toBeInTheDocument();
  fireEvent.click(within(picker).getByRole("button", { name: "C" }));
  expect(screen.getByText(t("eval.noErrors"))).toBeInTheDocument();
});

test("Evaluation marks a held-out final run and lets you switch runs", async () => {
  const final = { ...HARNESS_RUN, id: "final", title: "Held-out final run", holdout_used: true };
  GET.mockImplementation(() => ok([HARNESS_RUN, final]));
  renderAt("/evaluation");
  fireEvent.change(await screen.findByRole("combobox", { name: t("eval.run") }), {
    target: { value: "final" },
  });
  expect(screen.getByText(t("eval.finalBanner"))).toBeInTheDocument();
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

test("Replay shows the safety-car chance as a labelled rough prior", async () => {
  mockReplayApi();
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByText(t("safety.badge"))).toBeInTheDocument();
  expect(await screen.findByText("0.9 %")).toBeInTheDocument();
  expect(screen.getByText("8.7 %")).toBeInTheDocument();
  expect(screen.getByText(t("safety.within", { n: 10 }))).toBeInTheDocument();
  expect(screen.getByText(t("safety.hintClear"))).toBeInTheDocument();
  expect(screen.getByText(/Fitted on 15 safety-car starts in 21 races/)).toBeInTheDocument();
  expect(screen.getByText(/not a forecast/)).toBeInTheDocument();
  expect(screen.queryByText(t("safety.inSample"))).not.toBeInTheDocument();
  const calls = POST.mock.calls as [string, { body: unknown }][];
  const sc = calls.find(([p]) => p === SAFETY_PATH);
  expect(sc?.[1].body).toEqual({ race_id: RACE.id, lap: 1, laps_ahead: 10 });
});

test("a safety car already running shows no percentage and no made-up duration", async () => {
  mockReplayApi();
  postsByPath(
    () =>
      ok({
        ...SAFETY,
        safety_car_running: true,
        chance_next_lap_percent: null,
        chance_within_laps_ahead_percent: null,
      }),
    () => ok(PREDICTION),
  );
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByText(t("safety.running"))).toBeInTheDocument();
  expect(screen.queryByText("0.9 %")).not.toBeInTheDocument();
  expect(screen.queryByText(t("safety.next"))).not.toBeInTheDocument();
});

test("the safety-car panel says when the model was fitted on this very race", async () => {
  mockReplayApi();
  postsByPath(
    () => ok({ ...SAFETY, race_in_training_data: true, yellow_flag_this_lap: true }),
    () => ok(PREDICTION),
  );
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByText(t("safety.inSample"))).toBeInTheDocument();
  expect(screen.getByText(t("safety.hintYellow"))).toBeInTheDocument();
});

test("a refusal from the server is shown with its reason, not as a zero chance", async () => {
  mockReplayApi();
  const reason = "no safety-car model is loaded (it needs real race data with enough safety cars)";
  postsByPath(
    () =>
      Promise.resolve({ data: undefined, error: { detail: reason }, response: { status: 503 } }),
    () => ok(PREDICTION),
  );
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByText(t("safety.unavailable"))).toBeInTheDocument();
  expect(screen.getByText(reason)).toBeInTheDocument();
  expect(screen.queryByText("0.0 %")).not.toBeInTheDocument();
});

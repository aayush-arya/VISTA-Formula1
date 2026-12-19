import AxeBuilder from "@axe-core/playwright";
import { expect, type Page, test } from "@playwright/test";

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
    boxes: [
      { driver: "ALP", x: 0.1, y: 0.4, w: 0.12, h: 0.1, gap_ahead_s: null },
      { driver: "BRV", x: 0.4, y: 0.5, w: 0.12, h: 0.1, gap_ahead_s: 1.2 },
    ],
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
  estimated: false,
});

// Hand-written fixtures shaped like the API responses; the numbers are not results.
const EVAL_RUNS = [
  {
    id: "demo-run",
    title: "SYNTHETIC demo run (pipeline check, not results)",
    is_demo: true,
    note: "Offline stand-ins on a fictional race.",
    n_questions: 80,
    metric: "Error rate",
    races: ["2099_Demo_Grand_Prix"],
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
        n: 80,
        answered_rate: 1,
        unsupported_rate: 0.66,
        ref: "A",
      },
      {
        config: "E",
        system: "Rule-based, no LLM",
        provider: "rule-based-policy",
        is_mock: true,
        error_rate: 0.05,
        ci_low: 0.0,
        ci_high: 0.1,
        n: 80,
        answered_rate: 1,
        unsupported_rate: 0,
        ref: "A",
        diff_vs_ref: -0.55,
        diff_lo: -0.65,
        diff_hi: -0.45,
      },
    ],
    by_kind: [
      { config: "A", kind: "position", n: 12, error_rate: 0.95, mae: 4.98 },
      { config: "E", kind: "position", n: 12, error_rate: 0, mae: 0 },
    ],
    error_analysis: [
      { config: "A", category: "Unsupported claim", share: 1, count: 48 },
      { config: "E", category: "Prediction error", share: 1, count: 4 },
    ],
    failures: [
      {
        id: "A-1",
        config: "A",
        kind: "position",
        category: "Unsupported claim",
        title: "A: position, unsupported claim",
        detail: "x",
        question: "What position is ALP in after lap 5?",
        expected: "1",
        answer: "Typically 4.",
      },
      {
        id: "E-1",
        config: "E",
        kind: "degradation",
        category: "Prediction error",
        title: "E: degradation, prediction error",
        detail: "x",
        question: "Next lap?",
        expected: "2.8",
        answer: "1.4 s",
      },
    ],
  },
];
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
    id: "openf1",
    name: "OpenF1",
    provides: "Laps.",
    access: "Public API.",
    licence: "Unofficial project.",
    redistribution: "derived_only",
    redistribution_note: "Derived tables only.",
    status: "in_use",
  },
];

const sse = (event: string, data: object) =>
  `event: ${event}\ndata: ${JSON.stringify({ type: event, ...data })}\n\n`;
const CHAT_STREAM = [
  sse("tool_call", {
    id: "call-1",
    name: "get_race_state",
    arguments: { race_id: RACE.id, lap: 1 },
  }),
  sse("tool_result", {
    id: "call-1",
    name: "get_race_state",
    ok: true,
    data: { lap: 1 },
    error: null,
    latency_s: 0.01,
  }),
  sse("citation", {
    id: "2099:D5.2",
    article: "D5",
    title: "Safety vehicle (synthetic example)",
    text: "SYNTHETIC EXAMPLE: Cars may not overtake.",
    synthetic: true,
  }),
  sse("token", { text: "Not allowed [rule:2099:D5.2]." }),
  sse("done", {
    answer: "Not allowed [rule:2099:D5.2].",
    stop_reason: "answer",
    violations: [],
    iterations: 2,
    provider: "mock-rule-based",
    is_mock: true,
  }),
].join("");

async function mockApi(page: Page) {
  await page.route(/\/api\//, async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/api/, "");
    if (path === "/predict/degradation") {
      const req = route.request().postDataJSON() as { driver: string; laps_ahead: number };
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
          race_id: RACE.id,
          driver: req.driver,
          lap: 1,
          laps_ahead: req.laps_ahead,
          compound: "MEDIUM",
          tyre_life_at_prediction: 4 + req.laps_ahead,
          predicted_delta_s: 0.4213,
          meaning: "predicted lap time minus the race's reference pace, in seconds",
          model: "development baseline, linear regression",
          trained_on: [RACE.id],
          n_training_laps: 240,
          is_demo: true,
          caveat: "Development baseline, not a validated tyre degradation rate.",
        }),
      });
      return;
    }
    if (path === "/predict/safety-car") {
      await route.fulfill({
        status: 200,
        contentType: "application/json",
        body: JSON.stringify({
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
        }),
      });
      return;
    }
    if (path === "/copilot/chat") {
      await route.fulfill({ status: 200, contentType: "text/event-stream", body: CHAT_STREAM });
      return;
    }
    let body: unknown = { detail: "not found" };
    let status = 404;
    if (path === "/health") {
      body = { status: "ok", version: "test", data_mode: "demo", is_demo: true };
      status = 200;
    } else if (path === "/copilot/info") {
      body = {
        provider: "mock",
        model: null,
        is_mock: true,
        available: true,
        detail: null,
        sends_prompts_off_device: false,
      };
      status = 200;
    } else if (path === "/video/demo-clip-1/overlay") {
      body = OVERLAY;
      status = 200;
    } else if (path === "/eval/runs") {
      body = EVAL_RUNS;
      status = 200;
    } else if (path === "/models") {
      body = MODELS;
      status = 200;
    } else if (path === "/data/sources") {
      body = SOURCES;
      status = 200;
    } else if (path === "/races") {
      body = [RACE];
      status = 200;
    } else if (path.endsWith("/state")) {
      body = {
        race_id: RACE.id,
        lap: Number(url.searchParams.get("lap")),
        flag: "GREEN",
        is_demo: true,
        drivers: [row("ALP", 1), row("BRV", 2)],
        focus: null,
      };
      status = 200;
    }
    await route.fulfill({ status, contentType: "application/json", body: JSON.stringify(body) });
  });
}

test.beforeEach(async ({ page }) => {
  await mockApi(page);
});

test("library lists races and labels demo data", async ({ page }) => {
  await page.goto("/library");
  await expect(page.getByRole("heading", { name: "Race Library" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Demo Grand Prix (synthetic)" })).toBeVisible();
  await expect(
    page.getByTitle("Every number shown is synthetic demo data, not real race data."),
  ).toBeVisible();
});

test("opening a race shows the timing tower and keyboard lap scrubbing", async ({ page }) => {
  await page.goto("/library");
  await page.getByRole("link", { name: /Open replay/ }).click();
  await expect(page.getByRole("rowheader", { name: "ALP" })).toBeVisible();
  const slider = page.getByRole("slider");
  await slider.focus();
  await page.keyboard.press("Shift+ArrowRight");
  await expect(slider).toHaveValue("6");
});

test("home shows the hero and the replay shortcut opens the first race", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("heading", { name: /See the race/ })).toBeVisible();
  await page.getByRole("link", { name: "Enter race replay" }).first().click();
  await expect(page).toHaveURL(/\/races\/2099_Demo_Grand_Prix/);
  await expect(page.getByRole("rowheader", { name: "ALP" })).toBeVisible();
});

test("replay shows the video frame with a canvas, the track map and playback controls", async ({
  page,
}) => {
  await page.goto(`/races/${RACE.id}`);
  await expect(page.getByRole("img", { name: /Overlay frame: lap 1/ })).toBeVisible();
  await expect(page.getByRole("img", { name: /Abstract circuit map/ })).toBeVisible();
  const canvas = page.locator("canvas");
  await expect(canvas).toBeVisible();
  // The overlay was actually drawn: the canvas has non-transparent pixels.
  const drawn = await canvas.evaluate((c: HTMLCanvasElement) => {
    const ctx = c.getContext("2d");
    if (!ctx) return false;
    return ctx.getImageData(0, 0, c.width, c.height).data.some((v, i) => i % 4 === 3 && v > 0);
  });
  expect(drawn).toBe(true);
  await page.getByRole("button", { name: "Play", exact: true }).click();
  await expect(page.getByRole("button", { name: "Pause", exact: true })).toBeVisible();
  // The prediction sits apart from the measured values and says what it is.
  await expect(page.getByText("Development baseline", { exact: true })).toBeVisible();
  await expect(page.getByText("+0.42 s").first()).toBeVisible();
});

test("evaluation, models and data screens show real content, not error states", async ({
  page,
}) => {
  await page.goto("/evaluation");
  await expect(
    page.getByRole("table", { name: "Error rate by configuration with 95% interval" }),
  ).toBeVisible();
  await expect(page.getByRole("note")).toContainText("Synthetic demo run");
  await expect(
    page.getByRole("table", { name: /by configuration and question kind/ }),
  ).toBeVisible();
  await expect(page.getByText("A: position, unsupported claim")).toBeVisible();
  await page.getByRole("button", { name: "E", exact: true }).click();
  await expect(page.getByText("E: degradation, prediction error")).toBeVisible();
  await page.goto("/models");
  await expect(page.getByText("0.851")).toBeVisible();
  await expect(page.getByText("No results yet")).toBeVisible();
  await page.goto("/data");
  await expect(page.getByRole("table", { name: /Every data source/ })).toBeVisible();
  await expect(page.getByText("Never", { exact: true })).toBeVisible();
});

test("copilot answers with a tool call and a citation that opens its rule text", async ({
  page,
}) => {
  await page.goto(`/races/${RACE.id}`);
  await expect(page.getByText("Mock, not an LLM")).toBeVisible();
  await page.getByLabel("Ask the copilot").fill("Can cars overtake behind the safety car?");
  await page.getByRole("button", { name: "Send" }).click();
  await expect(page.getByText("get_race_state", { exact: true })).toBeVisible();
  const cite = page.getByRole("button", { name: /Rule 2099:D5\.2/ });
  await expect(cite).toBeVisible();
  await cite.click();
  await expect(page.getByText("Synthetic example text, not an FIA rule")).toBeVisible();
  await expect(page.getByText(/Cars may not overtake/)).toBeVisible();
});

test("replay has no axe violations with the chat answer and citation open", async ({ page }) => {
  await page.goto(`/races/${RACE.id}`);
  await page.getByRole("button", { name: "Can cars overtake behind the safety car?" }).click();
  await page.getByRole("button", { name: /Rule 2099:D5\.2/ }).click();
  await page.getByText("get_race_state", { exact: true }).click();
  const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
  expect(results.violations).toEqual([]);
});

for (const path of ["/", "/library", `/races/${RACE.id}`, "/evaluation", "/models", "/data"]) {
  test(`no axe violations on ${path}`, async ({ page }) => {
    await page.goto(path);
    await page.getByRole("main").waitFor();
    if (path.startsWith("/races/")) await page.getByRole("rowheader", { name: "ALP" }).waitFor();
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(results.violations).toEqual([]);
  });
}

// Tables scroll sideways on narrow screens; the scroll area must be reachable by keyboard.
for (const path of ["/evaluation", "/data", `/races/${RACE.id}`]) {
  test(`no axe violations on ${path} at a narrow width`, async ({ page }) => {
    await page.setViewportSize({ width: 600, height: 900 });
    await page.goto(path);
    await page.getByRole("main").waitFor();
    if (path.startsWith("/races/")) await page.getByRole("rowheader", { name: "ALP" }).waitFor();
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(results.violations).toEqual([]);
  });
}

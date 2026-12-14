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

async function mockApi(page: Page) {
  await page.route(/\/api\//, async (route) => {
    const url = new URL(route.request().url());
    const path = url.pathname.replace(/^\/api/, "");
    let body: unknown = { detail: "not found" };
    let status = 404;
    if (path === "/health") {
      body = { status: "ok", version: "test", data_mode: "demo", is_demo: true };
      status = 200;
    } else if (path === "/video/demo-clip-1/overlay") {
      body = OVERLAY;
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
});

for (const path of ["/", "/library", `/races/${RACE.id}`, "/evaluation", "/data"]) {
  test(`no axe violations on ${path}`, async ({ page }) => {
    await page.goto(path);
    await page.getByRole("main").waitFor();
    if (path.startsWith("/races/")) await page.getByRole("rowheader", { name: "ALP" }).waitFor();
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa"]).analyze();
    expect(results.violations).toEqual([]);
  });
}

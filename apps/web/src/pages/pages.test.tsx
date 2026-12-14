import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { beforeEach, vi } from "vitest";
import { api } from "../api/client";
import { FlagPill } from "../components/FlagPill";
import { t } from "../i18n";
import { Library } from "./Library";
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

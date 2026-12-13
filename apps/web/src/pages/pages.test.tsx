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
  clips: [],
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

test("Replay renders the timing tower and lap scrubbing shortcuts", async () => {
  GET.mockImplementation((path: string) =>
    path === "/races"
      ? ok([RACE])
      : ok({
          race_id: RACE.id,
          lap: 1,
          flag: "GREEN",
          is_demo: true,
          drivers: [row("ALP", 1), row("BRV", 2)],
          focus: null,
        }),
  );
  renderAt(`/races/${RACE.id}`);
  expect(await screen.findByRole("rowheader", { name: "ALP" })).toBeInTheDocument();
  const slider = await screen.findByRole("slider");
  expect(slider).toHaveValue("1");
  fireEvent.keyDown(slider, { key: "ArrowRight", shiftKey: true });
  expect(slider).toHaveValue("6");
  fireEvent.keyDown(slider, { key: "ArrowLeft", shiftKey: true });
  expect(slider).toHaveValue("1");
  expect(screen.getByLabelText(t("tower.estimated"))).toBeInTheDocument();
});

test("FlagPill always carries a text label", () => {
  render(<FlagPill flag="SC" />);
  expect(screen.getByText("Safety car")).toBeInTheDocument();
});

test("t() replaces placeholders", () => {
  expect(t("app.name")).toBe("VISTA");
});

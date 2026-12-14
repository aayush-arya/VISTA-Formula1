import type { components } from "../api/schema";

/** FICTIONAL values for Storybook only. Drivers, gaps and lap times are not real race data. */
export const DEMO_RACE: components["schemas"]["RaceSummary"] = {
  id: "2099_Demo_Grand_Prix",
  name: "Demo Grand Prix (synthetic)",
  year: 2099,
  laps: 30,
  drivers: 8,
  source: "synthetic",
  is_demo: true,
  clips: [
    {
      id: "demo-clip-1",
      title: "Synthetic overlay clip",
      start_lap: 10,
      end_lap: 20,
      duration_s: 30,
    },
  ],
};

const CODES = ["ALP", "BRV", "CHR", "DLT", "ECH", "FOX"];
const COMPOUNDS = ["SOFT", "MEDIUM", "HARD", "MEDIUM", "SOFT", "HARD"];

export const DEMO_ROWS: components["schemas"]["DriverStateOut"][] = CODES.map((driver, i) => ({
  driver,
  driver_number: i + 1,
  position: i + 1,
  gap_to_leader_s: i === 0 ? 0 : 1.1 * i + 0.3,
  gap_to_ahead_s: i === 0 ? null : 1.1,
  last_lap_s: 90.2 + i * 0.15,
  compound: COMPOUNDS[i] ?? "MEDIUM",
  tyre_life: 4 + i,
  pit_stops: i % 2,
  estimated: i === 4,
}));

export const DEMO_EVAL_ROWS: components["schemas"]["EvalRow"][] = [
  { config: "A", system: "LLM only", error_rate: 0.12, ci_low: 0.08, ci_high: 0.16, n: 240 },
  {
    config: "B",
    system: "+ rules retrieval",
    error_rate: 0.1,
    ci_low: 0.06,
    ci_high: 0.14,
    n: 240,
  },
  {
    config: "E",
    system: "Rule-based, no LLM",
    error_rate: 0.18,
    ci_low: 0.13,
    ci_high: 0.23,
    n: 240,
  },
];

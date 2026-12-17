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
      has_video: false,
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

// FICTIONAL numbers for stories and tests. They are not results of any system.
export const DEMO_EVAL_ROWS: components["schemas"]["EvalRow"][] = [
  {
    config: "A",
    system: "LLM only",
    provider: "prior-only-reference",
    is_mock: true,
    error_rate: 0.63,
    ci_low: 0.57,
    ci_high: 0.69,
    n: 240,
    answered_rate: 1,
    unsupported_rate: 0.66,
    ref: "A",
  },
  {
    config: "B",
    system: "+ rules retrieval",
    provider: "mock-rule-based",
    is_mock: true,
    error_rate: 0.46,
    ci_low: 0.4,
    ci_high: 0.52,
    n: 240,
    answered_rate: 0.5,
    unsupported_rate: 0,
    ref: "A",
    diff_vs_ref: -0.17,
    diff_lo: -0.24,
    diff_hi: -0.1,
  },
  {
    config: "E",
    system: "Rule-based, no LLM",
    provider: "rule-based-policy",
    is_mock: true,
    error_rate: 0.64,
    ci_low: 0.58,
    ci_high: 0.7,
    n: 240,
    answered_rate: 1,
    unsupported_rate: 0,
    ref: "A",
    diff_vs_ref: 0.01,
    diff_lo: -0.06,
    diff_hi: 0.08,
  },
];

export const DEMO_KIND_ROWS: components["schemas"]["KindRow"][] = [
  { config: "A", kind: "position", n: 12, error_rate: 0.95, mae: 4.98 },
  { config: "A", kind: "degradation", n: 12, error_rate: 0.37, mae: 1.04 },
  { config: "B", kind: "position", n: 12, error_rate: 1, mae: null },
  { config: "B", kind: "degradation", n: 12, error_rate: 0.32, mae: 0.92 },
];

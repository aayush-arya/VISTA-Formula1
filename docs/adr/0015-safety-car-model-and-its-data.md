# ADR 0015: Safety-car model: separate data, onset target, lap 1 apart

Status: accepted

## Context
A safety-car probability model needs safety cars to learn from. The five development races contain
none, and the one in the held-out British GP must not be used. More races were needed, but several
scripts read every file in `data/processed/laps/`: the tyre baseline (EXP-005), the evaluation
question set and the copilot's tyre model. Adding races there would silently change results that
are already logged or in progress.

## Decision
- The sixteen extra 2023 races go to `data/processed/safety_car_laps/` with their own list in
  `configs/safety_car_races.yaml`. A test keeps that list disjoint from the development races and
  the held-out race, and `load_races` drops the held-out race and refuses a race that appears in two
  folders.
- The races are every remaining race of the calendar, not a chosen subset, so the safety-car rate
  is not inflated by picking eventful races.
- The target is the lap on which a safety-car period starts, over laps where one is not already
  running. Lap 1 is modelled as a single rate, because 5 of the 15 starts are first-lap incidents.
- Track status comes from race-control messages by a heuristic. It was checked against the raw
  messages for all 21 races, which exposed two bugs with red flags (see `docs/DATA_STATEMENT.md`).
  Both are fixed with regression tests, and the six races already on disk did not change.

## Consequences
- Existing results are unaffected. The cost is a second data folder to keep in mind.
- The model is small-data by construction: 15 events. It is presented as a rough prior and its
  card lists what it cannot show.
- If more seasons are added later, they can join the same folder without touching the baseline.

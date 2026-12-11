# Experiment log

One entry per experiment: date, question, config file, git commit, result, decision.

| Date | Question | Config / commit | Result | Decision |
|---|---|---|---|---|
| 2026-12-11 | EXP-001: how well do constant / linear / gradient-boosting predict lap-time delta from tyre age, compound, race progress, track temp and rain? Leave-one-race-out over 3 races | `configs/races.yaml` (OpenF1 source), model seeds fixed (`random_state=0`); commit that adds this row | Mean MAE over held-out races: constant 3.58 s, linear 2.45 s, gbr 8.94 s. Per race: British gbr 20.35 s (!), Italian gbr 0.90 s, Monaco all models about 5.3 s, no better than constant. Removing TrackTemp/Rainfall (diagnostic run, not a configured experiment): gbr 1.17 s British, 1.13 s Italian. | **Development result only, not a final number.** gbr failure is explained by weather features acting as a race fingerprint with 2 training races (Monaco wet laps overlap British track temperatures). No held-out race has been chosen yet, so nothing here is reportable. Follow-ups below. |

## EXP-001 notes and known limitations
- Data: OpenF1, 2023 Italian, Monaco and British Grands Prix (968, 1516, 974 laps), downloaded without any login. Hand-written test fixtures are never used for results.
- Monaco 2023 is a mixed wet/dry race (intermediates and wets, deltas above 20 s for 124 laps). A single reference pace per race does not describe it; consider excluding wet-compound laps or modelling dry and wet separately.
- `TrackStatus` is derived from race control messages by a heuristic (see `vista.data.openf1`), not taken from the official track status. It reproduces the British GP virtual safety car on lap 32 and safety car on laps 33 to 38, but it must be validated further. One British lap (Gasly, lap 46, 156 s) is slow yet marked green, so slow laps from incidents can still pass the cleaning step.
- Lap 1 (standing start) is not excluded by `clean_laps`; its deltas are 13 to 14 s.
- `configs/races.yaml` has `seed: 42` but the baseline does not read it; model seeds are hard-coded. Wire the config seed through before further experiments.
- The held-out final-test race (`holdout_race_id`) is still null. Pick it before looking at more results, then exclude it from every development run.

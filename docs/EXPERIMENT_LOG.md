# Experiment log

One entry per experiment: date, question, config file, git commit, result, decision.

| Date | Question | Config / commit | Result | Decision |
|---|---|---|---|---|
| 2026-12-11 | EXP-001: how well do constant / linear / gradient-boosting predict lap-time delta from tyre age, compound, race progress, track temp and rain? Leave-one-race-out over 3 races | `configs/races.yaml` (OpenF1 source), model seeds fixed (`random_state=0`); commit that adds this row | Mean MAE over held-out races: constant 3.58 s, linear 2.45 s, gbr 8.94 s. Per race: British gbr 20.35 s (!), Italian gbr 0.90 s, Monaco all models about 5.3 s, no better than constant. Removing TrackTemp/Rainfall (diagnostic run, not a configured experiment): gbr 1.17 s British, 1.13 s Italian. | **Development result only, not a final number.** gbr failure is explained by weather features acting as a race fingerprint with 2 training races (Monaco wet laps overlap British track temperatures). No held-out race has been chosen yet, so nothing here is reportable. Follow-ups below. |
| 2026-12-12 | EXP-002: same baseline as EXP-001 after fixes (dry-tyre laps only, lap 1 dropped, config seed wired through) and with the held-out race excluded; leave-one-race-out over the 2 development races | `configs/races.yaml` (seed 42, holdout 2023_British_Grand_Prix); commit that adds this row | Mean MAE: constant 1.20 s, gbr 1.37 s, linear 2.48 s. Italian: constant 1.02, gbr 0.83, linear 3.56. Monaco: constant 1.38, linear 1.40, gbr 1.90. | **No model reliably beats the constant predictor.** With 2 development races each model trains on one race only, so conclusions about degradation modelling are not supported. Add more development races before drawing conclusions. |

## EXP-001 notes and known limitations
- Data: OpenF1, 2023 Italian, Monaco and British Grands Prix (968, 1516, 974 laps), downloaded without any login. Hand-written test fixtures are never used for results.
- Monaco 2023 is a mixed wet/dry race (intermediates and wets, deltas above 20 s for 124 laps). A single reference pace per race does not describe it; consider excluding wet-compound laps or modelling dry and wet separately.
- `TrackStatus` is derived from race control messages by a heuristic (see `vista.data.openf1`), not taken from the official track status. It reproduces the British GP virtual safety car on lap 32 and safety car on laps 33 to 38, but it must be validated further. One British lap (Gasly, lap 46, 156 s) is slow yet marked green, so slow laps from incidents can still pass the cleaning step.
- Lap 1 (standing start) is not excluded by `clean_laps`; its deltas are 13 to 14 s.
- `configs/races.yaml` has `seed: 42` but the baseline does not read it; model seeds are hard-coded. Wire the config seed through before further experiments.
- The held-out final-test race (`holdout_race_id`) is still null. Pick it before looking at more results, then exclude it from every development run.

## Held-out race decision (2026-12-12)
- Held-out final-test race: **2023 British Grand Prix** (dry, includes a virtual safety car on lap 32 and a safety car on laps 33 to 38). It is excluded from all development runs via `holdout_race_id`.
- Disclosure: EXP-001 was run before this decision and its leave-one-race-out numbers include this race (and the exploration printed its track-temperature range and a slow outlier lap). The race was therefore seen during development. Its role as an untouched test is weakened accordingly; no tuning was done on it, and no model was selected using its results.
- EXP-002 fixes: dry-only laps, lap 1 dropped, config seed used. Still open: validate the track-status heuristic on more races, and add development races.

# Model card: tyre lap-time baseline (development baseline)

## Summary
Predicts a lap's time delta in seconds relative to a per-race reference pace, from tyre age,
compound, race progress and rainfall. Three predictors are compared: a constant (training mean),
linear regression and gradient boosting. **This is a development baseline, not a validated
tyre-degradation model.** Code: `src/vista/models/tyre_baseline.py`.

## Intended use
A reference point for later prediction models and for the copilot ablations. Not for real race
decisions.

## Where it is used
The linear model, fitted on every development race and never on the held-out race, feeds three
places through one code path: the copilot's `predict_degradation` tool, `POST /predict/degradation`
and the "Tyre pace prediction" panel on the Replay screen. The panel is labelled a development
baseline and states what it was fitted on. For a development race the race is part of the training
data, so the number shown there is in-sample and is not a test; the panel says so. Only the held-out
race is out-of-sample, and its results are reported through the evaluation protocol, not read off
the screen.

## Data
OpenF1 laps for 5 development races (2023 Italian, Monaco, Bahrain, Hungarian, Abu Dhabi), cleaned
to dry-tyre laps on green-flag track status, excluding in/out laps and lap 1. Official results from
Jolpica were used to cross-check lap counts (all 20 drivers matched in each of the 6 downloaded
races; no driver differed by more than one lap). The 2023 British GP is the held-out final-test
race and has not been used for any training, tuning or model selection; note that early
exploration (EXP-001) did look at it, see `docs/EXPERIMENT_LOG.md`.

## Method
Leave-one-race-out: each race is predicted by a model trained on the other development races;
imputation medians come from the training races only. Fixed seed 42 from `configs/races.yaml`.
Features: TyreLife, RaceProgress, compound indicators, Rainfall. TrackTemp was dropped after it
reduced accuracy (EXP-004/005).

## Results (development races only, mean over held-out races)
| Model | MAE (s) | RMSE (s) |
|---|---|---|
| Constant | 1.005 | 1.548 |
| Linear | 0.851 | 1.401 |
| Gradient boosting | 0.870 | 1.453 |

Per race, the linear model beats the constant on Abu Dhabi, Bahrain, Hungarian and Italian and is
worse on Monaco (1.45 vs 1.32). Per-race 95% driver-cluster intervals exclude zero for these
differences; across races (n=5) the intervals overlap, so an overall improvement is not
established. No result on the held-out race exists yet.

## Limitations and failure cases
- Tyre age and compound alone do not beat the constant (EXP-004). The improvement comes from
  RaceProgress, which mixes fuel burn, track evolution and strategy. Do not read the coefficients as
  degradation rates.
- Monaco 2023 (wet start) is not modelled: wet-compound laps are excluded and the remaining laps are
  worse than constant.
- Few races: weather features can act as race fingerprints; TrackTemp did.
- `TrackStatus` is derived from race control messages by a heuristic and can miss slow incident
  laps (for example one 156 s lap in the British GP was marked green).
- Only 2023 races and one reference-pace definition (median of the fastest quarter of laps).
- Intervals ignore shared race events and are likely somewhat optimistic.

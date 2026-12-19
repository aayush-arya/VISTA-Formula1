# Model card: safety-car onset probability (development model)

## Summary
Gives the probability that a safety car period starts on a given lap, from the lap number, the
race length and whether there was a yellow flag on the previous lap. It is a **rough prior, not a
forecast**: it is fitted on 10 safety-car starts after lap 1 (plus 5 on lap 1) in 21 races. Code:
`src/vista/models/safety_car.py`; evaluation: `scripts/run_safety_car.py` (EXP-007).

## Intended use
A baseline number for the copilot and for the ablations ("how likely is a safety car in the next
few laps?"), always shown with its limits. Not for real race decisions.

## Data
21 races from the 2023 season, from OpenF1 race-control messages: the five development races in
`configs/races.yaml` and sixteen more listed in `configs/safety_car_races.yaml`. The sixteen were
added because the development races contain no safety car; they are every other race on the
season's calendar, chosen before any outcome was looked at. The 2023 British GP is held out and
was not read by any model code. The status of each lap is derived from race-control messages by a
heuristic that was checked against the raw safety-car messages (one for one in all 21 races); see
`docs/DATA_STATEMENT.md`.

## Target and method
- **Target:** a safety-car period starts on this lap. A period is a run of safety-car or red-flag
  laps (a safety car that runs into a red flag is one period). Virtual safety cars are not the
  target.
- **At-risk laps:** a lap is left out if a safety car or red flag was running on the previous lap,
  since a second one cannot start. 1,202 laps after lap 1 remain, with 10 starts.
- **Lap 1** is modelled alone, as the share of races with a first-lap safety car (5 of 21, 25%
  after adding half an event to each side), because first-lap incidents are a different mechanism.
- **After lap 1:** a constant rate against a logistic regression (C = 1, L2) on race progress and
  "yellow flag on the previous lap". Rates have half an event added to each side so none is zero.
  Race length is the highest lap number in the table, which is one more than the real distance in
  some races.
- **Evaluation:** leave one whole race out; log loss and Brier score per at-risk lap; 95% intervals
  from 4000 bootstrap draws that resample whole races. Seed 42.

## Results (development races only)
| Model, laps after the first | Log loss per lap | Difference to constant (95% CI) |
|---|---|---|
| Constant (0.87% per lap) | 0.04905 | |
| Race progress | 0.04779 | -0.00126 [-0.00218, -0.00043] |
| Yellow on previous lap | 0.04848 | -0.00057 [-0.00216, +0.00105] |
| Progress and yellow (the model) | 0.04705 | -0.00200 [-0.00385, -0.00052] |

Brier score per lap hardly changes (0.00827 for the constant, 0.00824 for the model). Fitted on all
21 races, the model says risk falls with race progress (about 1.2% per lap early, 0.4% late) and
rises after a yellow-flag lap (about 2.6 times the odds). From lap 10 of 60 with no yellow flag, it
gives about 9% for a safety car in the next 10 laps, and about 5% from lap 40.

Lap 1: a safety car started in 5 of 21 races, 23.8% (exact 95% interval 8.2% to 47.2%).

## Limitations and failure cases
- **Very few events.** 10 starts after lap 1, in 8 races, six of them in the first third of the
  race and one in the last (Australia lap 53, the safety car that came before two late red flags). The fall in risk with race progress rests
  on that split. The yellow-flag effect rests on 3 starts.
- **The improvement is small and partly an artefact of the metric.** Log loss improves because the
  model predicts lower risk late in the race, where nothing happened; Brier score does not move.
  Better-than-constant in 20 of 21 races is mostly that effect, not 20 confirmations.
- Three variants were compared without a multiplicity correction.
- **Calibration cannot be judged.** The three risk bins hold 1, 5 and 4 events.
- No weather, circuit, grid or driver information. Rain and street circuits clearly matter and are
  not in the model. One season only.
- A missed message in OpenF1 would be a missed event.
- The held-out British GP holds one safety car, so even its final test cannot show calibration.
- It says nothing about how long a safety car lasts, or whether a race will be red-flagged.

## Where it is used
One code path feeds the copilot's `predict_safety_car` tool, `POST /predict/safety-car` and the
"Safety-car chance" panel on the Replay screen, so the three can never disagree. The model is fitted
on the 21 non-held-out races (never the British GP) and is **refused** unless it saw at least 5
safety-car starts after lap 1; with fewer, the API answers 503 and the panel shows the reason, never
a chance. The demo bundle is one synthetic race, so in demo mode the panel shows that refusal. The
tool uses only what had happened by the end of the asked lap (a test checks that later laps cannot
change the answer), reports "no new safety car can start" while one is already out, and marks a
race that is part of the training data as in-sample. The tool is off by default in the evaluation's
tool sets, so ablation configurations and their saved answers are unchanged (ADR 0016).

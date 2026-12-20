# Model card: undercut outcome (development model)

## Summary
Gives the probability that a car which pits ends up ahead of the car it was chasing once that car
has also stopped, from the gap at the stop, the tyre-age difference and race progress. It is a
**rough prior, not a forecast**: it is fitted on 78 attempts in 16 races, and the gap is the only
input that adds anything out of sample. Code: `src/vista/data/pit_events.py` (attempts) and
`src/vista/models/undercut.py` (model); evaluation: `scripts/run_undercut.py` (EXP-008).

## Intended use
A baseline number for the copilot and the ablations ("is an undercut on likely to work?"), always
shown with its limits. Not for real race decisions.

## Data
The 21 non-held-out 2023 races also used by the safety-car model (OpenF1 lap tables; see
`docs/DATA_STATEMENT.md`). The held-out British GP was not read. Gaps and positions are derived from
cumulative lap time at the line, not from official timing.

## Target and method
An attempt, its exclusions and its outcome are defined in ADR 0017. The model is a standardised
logistic regression (C = 1) against the base rate, scored leave-one-race-out with log loss and Brier
score, with 95% intervals from 4000 bootstrap draws over whole races. Seed 42.

## Results (development races only)
| Model | Log loss per attempt | Difference to constant (95% CI) |
|---|---|---|
| Constant (53.8%) | 0.7108 | |
| Gap | 0.5930 | -0.118 [-0.209, -0.025] |
| Gap + tyre-age difference | 0.5899 | -0.121 [-0.219, -0.019] |
| Gap + age + progress (named in advance) | 0.6015 | -0.109 [-0.212, -0.003] |

Observed success by gap: under 1 s, 91% (23 attempts); 1 to 2 s, 42% (26); 2 to 3 s, 34% (29). In
three equal bins of 26 attempts the leave-one-race-out predictions were 0.27 / 0.55 / 0.81 against
0.27 / 0.50 / 0.85 observed. Fitted on all races, one more second of gap lowers the odds by a
factor of about 3.8 (coefficient -1.34); a lap of tyre-age advantage and race progress change them
only slightly.

## Limitations and failure cases
- **78 attempts, 16 races.** Two to nine per race, five races none. A few races move the result.
- **The attempts are conditional on the rival stopping.** 83 candidates where the car ahead stayed
  out and 109 where it stopped at the same time are excluded. Some of the 83 may be undercuts that
  held (not checked), so the base rate may be too low and the model answers "given the rival answers soon".
- **The gap effect is partly arithmetic**: a smaller gap is less to recover. The real driver is the
  track's pit-lane loss, which the model does not have and cannot learn from 16 tracks.
- **The model named in advance is not the best.** Gap alone is slightly better; the difference is
  inside the noise. Four variants were compared without correction.
- **Approximate gaps.** From lap times, not timing data; lapped or retired cars break the chain.
- Safety-car, VSC and red-flag windows are dropped, which removes the cases where a stop is cheapest.
- No compound offset, traffic, weather or driver information. One season.
- The held-out British GP was not used, and it has too few attempts to show calibration.
- It does not say how many laps the undercut needs or how the rival will respond.

## Where it is used
Nowhere yet. It is a development result; wiring it into the copilot, API and UI is a separate step.

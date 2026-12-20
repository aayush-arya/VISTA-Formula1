# ADR 0017: Undercut model: what counts as an attempt

Status: accepted

## Context
"Will the undercut work?" has no ground-truth column. It has to be built from lap tables, and the
way it is built decides what the number means. There are no official timing gaps, only lap times.

## Decision
- **Attempt.** A car A comes in on lap L (the lap before its stint number rises), and at the end of
  lap L-1 the car directly ahead, B, is no more than 3 s in front. B must not stop on laps L-1 to
  L+1 and must stop within 8 laps of L. The outcome is read on the lap after B's out-lap: success
  means A's cumulative time is lower than B's. A must not stop again before then.
- **Clean windows only.** A safety car, VSC or red flag in the window drops the attempt. Early
  (first 3 laps) and late stops are dropped, as are drivers with a missing lap time or under 90%
  of the race, and dry-race finishers with a single stint (their stops are missing from the data).
  Every exclusion is counted by reason and printed by the evaluation script.
- **Features** are what is known when A comes in: the gap, A's tyre age minus B's (clipped to 20),
  and race progress. Nothing after the decision lap can change them; a test checks this.
- **Model.** Logistic regression (C = 1, standardised) against the base rate with half an event
  added to each side, scored by leave-one-race-out log loss. The model named in advance is
  gap+age+progress. Whole-race bootstrap for intervals, as for the safety-car model.
- **Data.** The same 21 races as the safety-car model (the five development races plus sixteen
  more). The held-out British GP is dropped by `load_races`.
- **Offered only with enough data.** `is_usable` needs 30 attempts and 5 of each outcome.

## Consequences
- The estimate is conditional on the rival stopping soon, so it is not "the chance an undercut
  works" in general. The model card says so.
- The 3 s and 8-lap limits are modelling choices fixed before looking at outcomes.
- It is a development result on 78 attempts. It is not connected to the copilot, API or UI;
  that would be a separate decision after the model card's limits are accepted.

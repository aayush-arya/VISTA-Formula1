# ADR 0011: Evaluation protocol for the ablations

Status: accepted

## Context
The project asks whether grounding a language model in race state, trained predictions and retrieved
rules reduces errors. Answering it needs a fixed question set, a scoring rule, paired comparisons
and a guard that keeps the held-out race untouched.

## Decision
**Questions** are generated per race from lap tables with ground truth: position, gap to the car
ahead, tyre age, compound, track status, and the lap-time delta on the next lap (truth is the lap
time actually observed). Rule questions come from a JSON file of questions with expected clause
ids. Sampling is seeded per race, so a race's questions do not depend on the rest of the run.

**Configurations** (A to E): A model only; B adds rules retrieval; C adds the prediction tool; D
adds race state (a telemetry-derived stand-in for video-derived state until Phase 6); E is a fixed
policy over the same tools with no language model. Guardrails are on for B to D.

**Scoring** extracts a value from the answer (a trailing `ANSWER:` line, else per-kind patterns). A
missing value or an abstention counts as an error. Every wrong answer gets one category: no answer,
unsupported claim, misread tool result, prediction error, rule not cited, wrong rule cited. The
unsupported-number rate is measured for every configuration, including those with guardrails off.

**Statistics** resample race-and-lap scenarios (questions about one scenario share state). Differences
between configurations are paired on the same questions. Intervals are 95% percentile bootstrap.

**Splits.** Questions come from whole races. The prediction tool used for a race's questions is fitted
on the other development races only. The held-out race is refused unless `--final` is given, and a final
run evaluates that race and nothing else.

**Providers.** Without a provider, A to D use offline stand-ins and every row is labelled as such. A real
model is plugged in as `package.module:factory`, so the repository names no vendor and keys stay in
environment variables.

## Consequences
- State questions measure relaying, not perception, because truth and tool share code. The honest
  video-state comparison needs Phase 6.
- Stand-in runs test the pipeline and say nothing about any language model.
- The 1.0 s tolerance for the next-lap delta is a modelling choice and is stated with the results.
- Free-text parsing is imperfect, so a real model's answers need a hand check on a sample.

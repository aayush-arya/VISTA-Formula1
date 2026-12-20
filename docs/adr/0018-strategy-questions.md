# ADR 0018: Strategy questions: undercut calls scored against what happened

Status: accepted

## Context
EXP-009 showed that the state questions cannot separate a language model from a lookup: the answer
is scored against the same code the tool runs, and the fixed rule-based policy (E) matched the model
with the same tools (D). The central question needs questions where grounding could help and where
the truth does not come from any tool a system is given.

## Decision
- A new question kind, `undercut`: "After lap N, driver X is running directly behind another car and
  comes into the pits on the next lap. The car ahead stays out and pits within 8 laps. Once both have
  pitted, will X be ahead of that car? YES or NO." One question per undercut attempt (ADR 0017),
  at most 8 per race, sampled by seed. The question carries no gap or tyre information.
- **The truth is the race outcome**, read from the lap table after both cars had pitted. It is not
  produced by the tool.
- **A new tool, `predict_undercut(race_id, driver, lap)`**, opt-in like the safety-car tool. It reads
  the state at that lap (car ahead, gap, tyre ages), applies the undercut model and returns the
  chance of coming out ahead. It refuses what the model does not cover: the leader, a gap over 3 s,
  a safety car or red flag, a late lap, no model.
- **Leave one race out.** For a question about race X the tool's model is fitted on every other
  non-held-out race, never on X. The training attempts come from all 21 non-held-out races (the
  five development races plus the sixteen safety-car races), the evaluation questions from the same
  21 (`--include-extra-races`, because the five development races hold only about 31 attempts).
  The held-out British GP is neither trained on nor asked about in a development run, and a final
  run asks only about it. Tests check both.
- **Configurations** A (no tools), C (prediction tools, no race state), D (plus race state) and E
  (a fixed policy: yes if the tool says 50% or more). The offline reference for A answers with the
  more common outcome of the other races. Scoring accepts YES or NO only from the answer line or the
  start of a line; "there is no way to know" is not an answer.
- A separate config, `configs/eval_strategy_dev.yaml`, so the state run and its saved answers are
  untouched.
- The cache scope now sorts tool names (a set iterates in a different order in each Python process,
  which made some saved answers unreachable).

## Consequences
- The ceiling is the undercut model's own skill. Offline, the policy E scored 35% error on 77
  questions against 45% for always answering the more common outcome, with an interval that
  includes zero. A language model on top of the tool cannot beat the tool by much, and the
  comparison should be read as "is the tool's skill preserved", not "is the model smart".
- 77 questions from 21 races is a small test. The tool's model was selected before any outcome
  was looked at, but it sees the same kind of attempts it is asked about, in other races.
- Questions say nothing about video: "race state" is still a telemetry-derived stand-in.

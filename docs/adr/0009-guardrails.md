# ADR 0009: Guardrails as separate, tested modules

Status: accepted

## Context
The research question is whether grounding reduces errors, so unsupported numbers and invented
citations must be caught by code, not by prompting.

## Decision
Three independent modules in `vista.copilot.guardrails`, each unit-tested alone:
- **Numbers:** every number in an answer must appear in a tool result or in the question, compared
  at the precision the answer uses (half-up). Derived numbers (sums, percentages) are rejected
  unless a tool returned them, so the model has to ask a tool for arithmetic.
- **Citations:** every `[rule:ID]` must be a chunk a tool retrieved in this run.
- **Abstention:** if the draft fails, it gets one repair attempt, then the agent abstains. It also
  abstains when no tool returned data. The abstention text never repeats the unsupported claim and
  includes tool errors, so the user learns why.

The agent loop has an iteration cap. Each check has a switch so the ablation configurations can
turn it off.

## Consequences
- The number check is strict and will reject correct but unlisted arithmetic. That is intended.
- It checks that a number was supplied, not that it is used correctly in the sentence.
- Rule claims are checked only through citation ids, not by comparing meaning to the rule text.

# ADR 0016: Safety-car estimate in the copilot and API: opt-in tool, refuse when thin

Status: accepted

## Context
The safety-car model (ADR 0015) is a rough prior fitted on 15 safety-car starts. It should be
visible in the copilot and on the Replay screen, but two things could go wrong. A model fitted on
races that happen to hold no safety car would report a small "chance" that only reflects missing
events. And the evaluation defines each ablation configuration by the tools it lists; its saved
answers (a free-quota Gemini run in progress) are keyed on that list, so a new tool in a default
tool set would silently invalidate them.

## Decision
- `predict_safety_car` is added to the registry only when asked for (`build_registry(...,
  safety_car=True)`). The API asks for it; the evaluation does not, so configurations A to E keep
  exactly the tools they had and their cache keys do not change. A test locks the default set.
- The model is returned only if it saw at least `MIN_LATER_EVENTS` (5) safety-car starts after
  lap 1. Otherwise the tool and `POST /predict/safety-car` answer "unavailable" (503) with the
  reason, and the panel shows it. A refusal is not a zero chance.
- Inputs come only from laps up to the asked lap, plus the race length (known in advance). While a
  safety car or red flag is running the tool returns no probability and says it cannot say how long
  it will last. A race that is part of the training data is marked in-sample, as the tyre model's is.
- Reading the race folders is not wrapped in error handling: the same race in two folders or an
  unreadable file fails loudly instead of becoming a silent "no model".
- The held-out race is excluded when fitting, exactly as for the tyre model.

## Consequences
- The copilot can answer "what is the chance of a safety car soon?" with numbers a guardrail can
  check, and the answer carries its caveat. It cannot answer how long a safety car will last.
- Adding the tool to an ablation configuration later is a deliberate change that needs a new run,
  not a side effect of this feature.
- With the demo bundle the panel always shows the refusal, which is correct: one synthetic race
  cannot support a model.

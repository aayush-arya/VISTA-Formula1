# ADR 0013: A free-tier model for ablations A to D

Status: accepted

## Context
The research question needs a real language model in configurations A to D. The project has no
budget for API fees, so the model must run on a free key with no billing account linked.

The project's own AI Studio rate-limit page (read 2026-12-17) shows these free text models
(requests per minute / tokens per minute / requests per day):

| Model | RPM | TPM | RPD |
|---|---|---|---|
| Gemini 3.8 Flash, 3.6 Flash, 4 Hydrogen, 3 Flash | 5 | 250K | 20 |
| Gemini 3.5 Flash Lite, 3.1 Flash Lite | 15 | 250K | 500 |
| Gemini 2.5 Flash Lite | 10 | 250K | 20 |
| Gemma 4 26B, 31B | 30 | 16K | 14,400 |
| Gemini 3.1 Pro, 4 Carbon, 4 Neon | 0 | 0 | 0 (not free) |

A full run is about 3,000 requests, and a reduced one (about 120 questions) about 1,000. At 20 a
day the strongest free models would need weeks, so they are not practical.

## Decision
Use `gemini-3.5-flash-lite` (500 requests a day). The adapter (`vista.copilot.gemini`) is a normal
`LLMProvider`, selected with `--provider vista.copilot.gemini:build_gemini_provider`.

- **Throttle and limits.** Calls are spaced 4.5 s apart. A per-minute error is waited out and
  retried. A daily-quota error raises `QuotaExhaustedError` and stops the run.
- **Resumable.** Every finished answer is cached on disk (`evaluation/answer_cache.py`). Running the
  same command again after the quota resets continues from where it stopped. The cache also makes a
  finished run reproducible by replaying recorded answers.
- **Question count.** The development run uses a small `--per-kind` (about 4) so it fits in a few
  days of free quota. This widens the confidence intervals; the write-up says so.
- **Key handling.** The key is read from `GEMINI_API_KEY` in the user's own terminal. It is never
  written to a file, never logged, and redacted from error messages.
- **Smoke test.** `scripts/gemini_smoke.py` makes three real requests to check the request format
  before any long run.

## Consequences
- The comparison is grounded versus ungrounded for a small, fast model, not a frontier model. Results
  should be described that way.
- Google documents that this model ignores `temperature`, so answers are not deterministic. Reproduce
  a run from its answer cache, not by re-asking.
- Free-tier prompts and outputs are used by Google to improve its products. Only public lap data and
  the synthetic demo rules are sent. Nothing private may be added to prompts.
- The adapter was written from Google's docs. The docs did not state the Python exception classes, the
  usage-token attribute path or the shape of a user-input step, so those are handled defensively and
  verified by the smoke test, not assumed.
- Quotas are per project and can change. The numbers above are those shown on 2026-12-17.
- The held-out final run needs its own request budget and is run once.

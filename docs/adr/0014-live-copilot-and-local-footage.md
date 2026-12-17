# ADR 0014: The live model in the app, and local footage in the replay

Status: accepted

## Context
Until now the app's copilot was always the rule-based mock, and the replay never played real video.
Both were stand-ins from earlier phases. The Gemini adapter (ADR 0013) and the footage endpoint now
exist, so the app can use them.

## Decision: the live copilot
- The **server** picks the provider from `VISTA_COPILOT_PROVIDER` (`mock`, the default, or
  `gemini`). A request cannot choose, so a browser can never spend the owner's free quota. The old
  `provider` field was removed from the chat request.
- `GET /copilot/info` reports the provider, the model, whether it is a mock, whether it is
  available and what leaves the machine. The chat panel reads it, so the badge always matches what
  answers. A live model is labelled with its name; the mock keeps "Mock, not an LLM".
- Gemini needs `GEMINI_API_KEY` in the environment of the process that runs the API. It is never
  read from a file and never sent to the browser. A missing key makes the chat answer 503 with the
  reason, and the panel shows it instead of a blank failure.
- A provider failure mid-answer arrives as a single `error` event (kinds `quota` and `provider`)
  instead of `done`. The panel keeps the tool steps already shown.
- Every answer from a real model goes through the same guardrails as the mock: numbers must appear
  in a tool result and citations in retrieved rules. A test shows an ungrounded answer is withheld.
- One throttle is shared by all chats, so the free per-minute limit holds across concurrent users.
  The API and an evaluation run have separate throttles and share one daily quota.
- With a live model the panel says that the question and tool results are sent to Google, which may
  use free-tier prompts to improve its products.

## Decision: local footage
- Footage lives in the git-ignored `footage/` folder and is described by `footage/manifest.json`
  (see `docs/FOOTAGE.md`). Only clips listed there, whose file is present, are offered and served.
- `GET /video/{clip}/stream` supports range requests, so seeking works. It serves nothing in demo
  mode, which stays synthetic-only.
- A clip may carry `lap_starts_s`, the video time at which each lap begins, read off by hand. It
  links the lap slider to the video. It is a manual annotation, not a measured sync; the alignment
  error is reported only when Phase 6 measures it.
- Overlay boxes for real clips come from `footage/overlay/<clip>.json`, written by the perception
  stage (Phase 6). Until then a real clip plays without boxes and the panel says so.
- The video is muted and drawn with `object-contain`. Overlay boxes assume a 16:9 frame.

## Consequences
- Real footage and a real model can be tried locally today; neither is available in CI, so the
  automated tests use fakes and placeholder bytes and say so.
- The free daily quota is shared between chat and evaluation runs. Chat during a long run slows it.
- The manifest is trusted local input. File names must be bare names with a `.mp4` or `.webm`
  suffix, and ids are limited to letters, digits, `_` and `-`.

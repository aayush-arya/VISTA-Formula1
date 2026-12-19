# Data statement

Record every data source here before it is used. Update as the project grows.

| Source | What it provides | Access | Licence / terms | Redistributed? |
|---|---|---|---|---|
| FastF1 (optional) | Laps, tyres, weather, telemetry | Python library; version 3.9 introduces an F1TV account login (Access plan or higher) which its docs say is required for the live timing client. Verified 2026-12-12 with FastF1 3.10.0: loading a 2023 race without credentials fails to load timing data (see ADR 0003); opt-in only | Check current terms | Derived tables only |
| OpenF1 | Laps, stints, pit, race control, weather (default source) | Public API `https://api.openf1.org/v1`, historical data from 2023 needs no login (official docs, read 2026-12-11) | Unofficial project, not affiliated with the F1 companies; F1 marks belong to Formula One Licensing B.V. No rate limit or data licence is stated on the docs page, so requests are throttled to 1 per second with backoff. Terms to be re-checked before publishing derived data | Derived tables only; raw API cache is git-ignored |
| Jolpica-F1 | Official race results (grid, finishing position, status, laps completed), used to cross-check lap tables | Public API `https://api.jolpi.ca/ergast/f1`; unauthenticated limits 4 req/s burst and 500 req/hour sustained, `Retry-After` on 429 (docs read 2026-12-12; stated to decrease in future) | Free for non-commercial use; data under CC BY-NC-SA 4.0 (attribution and share-alike apply to redistributed data). Volunteer-run, no uptime or accuracy guarantee. Do not resell or repackage | Derived tables only, with attribution; raw cache git-ignored |
| FIA regulations | Rule text for retrieval | Public PDFs | FIA terms | No (cite article numbers) |
| Race video | Frames for detection and tracking | Local only | Owned by the rights holder | No. Never commit raw footage |

Notes:
- Confirm with the project supervisor that research use of footage is permitted.
- Publish code, derived data and short overlay outputs only where allowed.

## Races used

| Set | Races | Used for |
|---|---|---|
| Development | 2023 Italian, Monaco, Bahrain, Hungarian, Abu Dhabi | Tyre baseline (EXP-005), evaluation questions, the copilot's tyre model |
| Safety-car | 16 more 2023 races, listed in `configs/safety_car_races.yaml` | Safety-car model only |
| Held out | 2023 British | Final reporting only. Never trained on or tuned on |

The safety-car races were added on 2026-12-19 because the development races contain no safety car at all. The rule was fixed before looking at any outcome: every remaining race on OpenF1's 2023 calendar (22 races; testing is not a race and Emilia Romagna was cancelled), so the safety-car rate is not inflated by choosing eventful races. Their lap tables live in `data/processed/safety_car_laps/`, apart from `data/processed/laps/`, because several scripts read every file in the latter; keeping them separate leaves the tyre baseline, the evaluation question set and the copilot's model unchanged.

## Track status: how it is derived and how far to trust it

OpenF1 has no per-lap track status, so each lap's status is derived from race-control messages by a heuristic (`_status_windows` in `src/vista/data/openf1.py`). It was validated against the raw messages of all 21 non-held-out races: the derived safety-car periods match the raw "SAFETY CAR DEPLOYED" messages one for one (15 periods from 15 deployments, start laps within one lap), and virtual safety cars match too.

Validating it on races with red flags found two bugs, fixed on 2026-12-19: a track-wide red flag never closed (a missing sector is NaN, which never matches itself), and a red flag left the running safety car open for the rest of the race. Rebuilding the six races already on disk with the fix changed no lap, so no logged result was affected.

Known limits:
- If OpenF1 is missing race-control messages for a race, a safety car in it would be missed. This cannot be checked from OpenF1 alone.
- The field may follow the safety car for a lap after a restart; that is not represented.
- A safety car that runs into a red flag is counted as one period, because a lap overlapping both shows only the red flag.
- Race length is taken as the highest lap number in the table, which is one more than the real distance for some races (for example Italy 52 against 51).

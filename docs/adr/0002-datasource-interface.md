# ADR 0002: DataSource interface and default source

Status: accepted

## Context
FastF1 3.9+ asks for an F1 account login. Lap tables must come from a source that works for anyone
who clones the repo, without a paid login.

## Decision
- `vista.data.source.DataSource` is a Protocol: `load_race_laps(race) -> DataFrame` with the columns
  in `vista.data.schema.REQUIRED_LAP_COLUMNS`.
- Default implementation: OpenF1 (`vista.data.openf1`), historical data from 2023, no login.
- Official results come from Jolpica (`vista.data.jolpica`) and are used to cross-check lap tables
  (`vista.data.validation`), not as a lap-time source.
- FastF1 is an optional extra and an opt-in source (`--source fastf1`).
- A shared `CachedJsonClient` provides a disk cache, a minimum request interval, an hourly budget
  and retry with `Retry-After`, so every source throttles the same way. Tests never use the network.

## Consequences
OpenF1 `laps` lacks tyre and track-status columns; they are derived from `stints`, `pit` and
`race_control` (the track-status derivation is a heuristic, see the code and EXPERIMENT_LOG).
Rate limits for OpenF1 are not documented, so the 1 request/second throttle is our own choice.

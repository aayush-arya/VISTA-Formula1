# ADR 0003: FastF1 authentication blocker

Status: accepted

## Finding (verified 2026-12-12)
With FastF1 3.10.0 and no credentials, `Session.load()` for the 2023 Italian Grand Prix signs in to
an F1 account, logs "No F1 account credentials available", fails to load timing and track status
data, and `session.laps` then raises `DataNotLoadedError`. The FastF1 docs describe authentication
as needed for the live timing client; in this version it is also needed for post-session data.
The warning text names the environment variables `F1_USERNAME` and `F1_PASSWORD`.

## Decision
OpenF1 stays the default data source. FastF1 remains optional; anyone who has an eligible F1 account
may opt in by setting those variables themselves. The project never stores or requests credentials,
and CI does not use FastF1.

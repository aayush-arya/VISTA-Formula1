# Data statement

Record every data source here before it is used. Update as the project grows.

| Source | What it provides | Access | Licence / terms | Redistributed? |
|---|---|---|---|---|
| FastF1 (optional) | Laps, tyres, weather, telemetry | Python library; version 3.9 introduces an F1TV account login (Access plan or higher) which its docs say is required for the live timing client. Whether post-session loads work without login is not verified here | Check current terms | Derived tables only |
| OpenF1 | Laps, stints, pit, race control, weather (default source) | Public API `https://api.openf1.org/v1`, historical data from 2023 needs no login (official docs, read 2026-12-11) | Unofficial project, not affiliated with the F1 companies; F1 marks belong to Formula One Licensing B.V. No rate limit or data licence is stated on the docs page, so requests are throttled to 1 per second with backoff. Terms to be re-checked before publishing derived data | Derived tables only; raw API cache is git-ignored |
| Jolpica-F1 | Results, standings | Public API | Check current terms | Derived tables only |
| FIA regulations | Rule text for retrieval | Public PDFs | FIA terms | No (cite article numbers) |
| Race video | Frames for detection and tracking | Local only | Owned by the rights holder | No. Never commit raw footage |

Notes:
- Confirm with the project supervisor that research use of footage is permitted.
- Publish code, derived data and short overlay outputs only where allowed.

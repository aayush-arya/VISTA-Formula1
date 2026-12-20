# VISTA

**Video-Informed Strategy and Telemetry Assistant**
A video-grounded race strategy copilot for Formula 1.

VISTA turns real race footage into a model of what is happening on track, aligns it with real
telemetry, predicts strategy-relevant quantities, and uses an LLM agent with rule retrieval to
explain and recommend decisions with traceable numbers and citations.

## Modules
| Module | Path | Status |
|---|---|---|
| Data pipeline (FastF1) | `src/vista/data` | started |
| Tyre degradation baseline | `src/vista/models` | started |
| Safety-car onset prior | `src/vista/models` | built; rough prior from 15 events, see its model card |
| Undercut outcome prior | `src/vista/models` | development result from 78 attempts; not wired in, see its model card |
| Perception (YOLOv8 + ByteTrack, OCR) | `src/vista/perception` | planned |
| Video-telemetry sync | `src/vista/sync` | planned |
| Copilot (tools + RAG) | `src/vista/copilot` | planned |
| Evaluation and ablations | `src/vista/evaluation` | harness built; real-model runs pending |
| Dashboard and overlay renderer | `src/vista/app` | planned |

## Quickstart
Python 3.12, [uv](https://docs.astral.sh/uv/) and Node.js with pnpm are required.

```bash
uv sync --extra fastf1 --extra api        # Python environment from uv.lock
pnpm install                              # web dependencies
uv run pytest                             # Python tests (offline, fixtures only)
uv run ruff check . && uv run pyright     # lint and type check
pnpm --filter @vista/web test             # web unit tests
PW_CHANNEL=chrome pnpm --filter @vista/web e2e   # browser tests using your installed Chrome
pnpm --filter @vista/web storybook        # component catalogue on :6006
uv run uvicorn vista_api.main:app --reload   # API on :8000
uv run python scripts/run_eval.py         # ablation evaluation on the development races (stand-ins unless --provider)
uv run python scripts/gemini_smoke.py     # 3 real requests: check a free Gemini key before a long run (see ADR 0013)
docker compose -f infra/docker-compose.yml up --build   # api + web
```

### Live model and local footage
The app answers with the rule-based mock unless you choose a live model. To use the free Gemini
tier, set the key in the same window that runs the API (never put it in a file):

```powershell
$env:GEMINI_API_KEY = Read-Host "Paste key"
$env:VISTA_COPILOT_PROVIDER = "gemini"
uv run uvicorn vista_api.main:app --reload
```

The chat panel then names the model and says what is sent to Google. See `docs/adr/0014`. To play
your own clips, follow `docs/FOOTAGE.md`.

Windows PowerShell uses the same commands. `make data` and `make baseline` remain for the data
pipeline.

## Conventions
- Split by race, never by lap. One race is held out for final reporting.
- Every experiment has a config in `configs/`, a fixed seed and an entry in `docs/EXPERIMENT_LOG.md`.
- Raw footage and caches are never committed (see `.gitignore` and `docs/DATA_STATEMENT.md`).
- Each trained model gets a short model card in `docs/`.

## Phase 1 checklist (weeks 1 to 3)
- [ ] Run `make data` for 3 candidate races and inspect safety cars, weather and stints
- [ ] Freeze the race list and choose the held-out final test race
- [ ] EDA notebook: stint lengths, degradation per compound, pit windows
- [ ] Run `make baseline` and record results in the experiment log
- [ ] Confirm footage licensing with the supervisor
- [ ] Fill in `docs/DATA_STATEMENT.md`

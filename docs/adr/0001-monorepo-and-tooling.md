# ADR 0001: Monorepo layout and tooling

Status: accepted

## Context
The project has a Python research core, an API and a web app that must evolve together and run on
Windows, Linux, macOS and CI.

## Decision
- One repository: `src/vista` (core library, no web code), `apps/api`, `apps/web`, `design`, `infra`.
- Python: `uv` with a committed `uv.lock`; dependencies live only in `pyproject.toml`. Heavy ML
  packages are optional extras (`vision`, `copilot`, `fastf1`).
- Quality gates: ruff, pyright, pytest with a coverage floor, pre-commit, gitleaks.
- Web (Phase 0, once Node is available): pnpm workspace, Vite, TypeScript strict.

## Consequences
CI and Docker images for the API stay small. The coverage floor starts at 50% and is raised as
the data adapters gain fixture tests.

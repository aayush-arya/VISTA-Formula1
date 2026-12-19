"""Runtime settings, read from environment variables (no secrets live in the repo)."""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


@dataclass(frozen=True)
class Settings:
    data_mode: str  # "demo" (committed synthetic bundle) or "local" (downloaded real lap tables)
    demo_dir: Path
    laps_dir: Path
    footage_dir: Path  # git-ignored; real footage is only ever read from here
    configs_dir: Path = ROOT / "configs"  # data source and model registries
    regulations_dir: Path = ROOT / "data" / "regulations"  # git-ignored <season>.txt files
    eval_dir: Path = ROOT / "reports" / "eval"  # git-ignored saved evaluation runs
    safety_car_laps_dir: Path = ROOT / "data" / "processed" / "safety_car_laps"  # git-ignored
    copilot_provider: str = "mock"  # "mock" (rule-based stand-in) or "gemini" (needs GEMINI_API_KEY)

    @classmethod
    def from_env(cls) -> Settings:
        mode = os.environ.get("VISTA_DATA_MODE", "demo")
        if mode not in ("demo", "local"):
            raise ValueError("VISTA_DATA_MODE must be 'demo' or 'local'")
        provider = os.environ.get("VISTA_COPILOT_PROVIDER", "mock")
        if provider not in ("mock", "gemini"):
            raise ValueError("VISTA_COPILOT_PROVIDER must be 'mock' or 'gemini'")
        return cls(
            data_mode=mode,
            demo_dir=Path(os.environ.get("VISTA_DEMO_DIR", ROOT / "demo_bundle")),
            laps_dir=Path(os.environ.get("VISTA_LAPS_DIR", ROOT / "data" / "processed" / "laps")),
            footage_dir=Path(os.environ.get("VISTA_FOOTAGE_DIR", ROOT / "footage")),
            configs_dir=Path(os.environ.get("VISTA_CONFIGS_DIR", ROOT / "configs")),
            regulations_dir=Path(os.environ.get("VISTA_REGULATIONS_DIR", ROOT / "data" / "regulations")),
            eval_dir=Path(os.environ.get("VISTA_EVAL_DIR", ROOT / "reports" / "eval")),
            safety_car_laps_dir=Path(
                os.environ.get("VISTA_SAFETY_CAR_LAPS_DIR", ROOT / "data" / "processed" / "safety_car_laps")
            ),
            copilot_provider=provider,
        )

"""The committed OpenAPI schema (web client contract) must match the running API."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_committed_openapi_matches_api():
    spec = importlib.util.spec_from_file_location("export_openapi", ROOT / "scripts" / "export_openapi.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod.OUT.read_text(encoding="utf-8") == mod.render(), (
        "openapi.json is stale: run `python scripts/export_openapi.py && pnpm --filter @vista/web gen:api`"
    )

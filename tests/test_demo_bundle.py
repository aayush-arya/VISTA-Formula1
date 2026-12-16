"""The committed synthetic demo bundle must match what its generator produces."""
import importlib.util
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_committed_bundle_matches_generator(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("make_demo_bundle", ROOT / "scripts" / "make_demo_bundle.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "OUT", tmp_path)
    mod.main()
    for name in ("races.json", f"laps/{mod.RACE_ID}.json", f"overlay/{mod.CLIP_ID}.json",
                 "rules/demo_rules.json", "rules/demo_questions.json"):
        assert (tmp_path / name).read_text(encoding="utf-8") == (ROOT / "demo_bundle" / name).read_text(
            encoding="utf-8"
        ), f"{name} is stale: run python scripts/make_demo_bundle.py"
    # The evaluation run holds bootstrap floats, so compare it structurally, not byte for byte.
    fresh = json.loads((tmp_path / "eval" / "demo-run.json").read_text(encoding="utf-8"))
    committed = json.loads((ROOT / "demo_bundle" / "eval" / "demo-run.json").read_text(encoding="utf-8"))
    assert _same(fresh, committed), "eval/demo-run.json is stale: run python scripts/make_demo_bundle.py"


def _same(a, b):
    if isinstance(a, dict) and isinstance(b, dict):
        return a.keys() == b.keys() and all(_same(a[k], b[k]) for k in a)
    if isinstance(a, list) and isinstance(b, list):
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b, strict=True))
    if isinstance(a, float) or isinstance(b, float):
        return a == pytest.approx(b, abs=2e-3)
    return a == b


def test_bundle_is_labelled_synthetic():
    readme = (ROOT / "demo_bundle" / "README.md").read_text(encoding="utf-8")
    assert "SYNTHETIC" in readme

"""The committed synthetic demo bundle must match what its generator produces."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_committed_bundle_matches_generator(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("make_demo_bundle", ROOT / "scripts" / "make_demo_bundle.py")
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    monkeypatch.setattr(mod, "OUT", tmp_path)
    mod.main()
    for name in ("races.json", f"laps/{mod.RACE_ID}.json", f"overlay/{mod.CLIP_ID}.json", "eval/demo-run.json", "rules/demo_rules.json"):
        assert (tmp_path / name).read_text(encoding="utf-8") == (ROOT / "demo_bundle" / name).read_text(
            encoding="utf-8"
        ), f"{name} is stale: run python scripts/make_demo_bundle.py"


def test_bundle_is_labelled_synthetic():
    readme = (ROOT / "demo_bundle" / "README.md").read_text(encoding="utf-8")
    assert "SYNTHETIC" in readme

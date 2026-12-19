"""The safety-car race list must never overlap the development set or the held-out race."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _ids(path: Path) -> list[str]:
    cfg = yaml.safe_load(path.read_text(encoding="utf-8"))
    return [f"{r['year']}_{r['event'].replace(' ', '_')}" for r in cfg["races"]]


def test_safety_car_races_do_not_overlap_the_development_or_held_out_races():
    races = yaml.safe_load((ROOT / "configs" / "races.yaml").read_text(encoding="utf-8"))
    dev = _ids(ROOT / "configs" / "races.yaml")
    extra = _ids(ROOT / "configs" / "safety_car_races.yaml")
    assert not set(extra) & set(dev), "a race appears in both lists"
    assert races["holdout_race_id"] not in extra
    assert len(extra) == len(set(extra)), "duplicate race in the safety-car list"


def test_fetch_script_can_write_somewhere_other_than_the_default_folder():
    text = (ROOT / "scripts" / "fetch_laps.py").read_text(encoding="utf-8")
    assert "--out-dir" in text and 'Path(args.out_dir)' in text

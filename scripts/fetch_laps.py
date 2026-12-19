"""Download and cache lap tables for every race listed in a config file.

Default source is OpenF1 (no login needed for 2023 onwards). `--source fastf1` keeps the previous
FastF1 loader, which may require an F1 account login in FastF1 3.9+.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from vista.data.schema import RaceRef, missing_columns  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default="configs/races.yaml")
    ap.add_argument("--source", choices=["openf1", "fastf1"], default="openf1")
    ap.add_argument(
        "--out-dir", default="data/processed/laps",
        help="Where to write the lap tables. Several scripts read EVERY file in the default folder, "
        "so races that must stay out of the tyre baseline and the evaluation go elsewhere.",
    )
    args = ap.parse_args()

    cfg = yaml.safe_load(Path(args.config).read_text(encoding="utf-8"))
    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    if args.source == "openf1":
        from vista.data.openf1 import OpenF1Source

        source = OpenF1Source()
        load = source.load_race_laps
    else:
        from vista.data.fastf1_loader import enable_cache, load_race_laps

        enable_cache()

        def load(race: RaceRef):
            return load_race_laps(race.year, race.event, cfg.get("session", "R"))

    for r in cfg["races"]:
        race = RaceRef(r["year"], r["event"])
        print(f"loading {race.race_id} from {args.source} ...")
        df = load(race)
        missing = missing_columns(list(df.columns))
        if missing:
            raise SystemExit(f"{race.race_id}: missing columns {missing}")
        path = out_dir / f"{race.race_id}.parquet"
        df.to_parquet(path, index=False)
        print(f"  {len(df)} laps -> {path}")


if __name__ == "__main__":
    main()

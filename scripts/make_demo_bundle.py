"""Generate the SYNTHETIC demo bundle in demo_bundle/ (seeded, fully fictional, not real F1 data).

The bundle lets anyone who clones the repo run the UI without any downloaded data or footage:
a fictional race, fictional drivers/teams and a procedural overlay clip. Everything is labelled
`is_demo: true` and `source: "synthetic"`.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

OUT = Path(__file__).resolve().parents[1] / "demo_bundle"
RACE_ID = "2099_Demo_Grand_Prix"
CLIP_ID = "demo-clip-1"
N_LAPS = 30
SC_LAPS = {14, 15, 16}
DRIVERS = [("ALP", 11, "Team Alpha"), ("BRV", 22, "Team Alpha"), ("CHR", 33, "Team Bravo"),
           ("DLT", 44, "Team Bravo"), ("ECH", 55, "Team Charlie"), ("FOX", 66, "Team Charlie"),
           ("GLD", 77, "Team Delta"), ("HTL", 88, "Team Delta")]
COMPOUND_PACE = {"SOFT": -0.5, "MEDIUM": 0.0, "HARD": 0.4}
DEGRADATION = {"SOFT": 0.08, "MEDIUM": 0.05, "HARD": 0.03}


def make_laps(rng: np.random.Generator) -> list[dict]:
    rows = []
    for i, (code, number, team) in enumerate(DRIVERS):
        base = 92.0 + 0.15 * i + rng.normal(0, 0.1)
        pit_lap = int(rng.integers(11, 21))
        first = ["SOFT", "MEDIUM", "MEDIUM", "SOFT"][i % 4]
        second = "HARD" if first != "HARD" else "MEDIUM"
        for lap in range(1, N_LAPS + 1):
            stint = 1 if lap <= pit_lap else 2
            compound = first if stint == 1 else second
            start = 1 if stint == 1 else pit_lap + 1
            tyre_life = (lap - start) + (0 if stint == 1 else 0)
            t = base + COMPOUND_PACE[compound] + DEGRADATION[compound] * tyre_life \
                - 0.03 * lap + rng.normal(0, 0.15)
            is_pit = lap in (pit_lap, pit_lap + 1)
            if lap == pit_lap:
                t += 3.0
            if lap == pit_lap + 1:
                t += 20.0
            status = "4" if lap in SC_LAPS else "1"
            if lap in SC_LAPS:
                t += 25.0
            rows.append({
                "Driver": code, "DriverNumber": number, "Team": team, "LapNumber": lap,
                "LapTimeS": round(float(t), 3), "Stint": stint, "Compound": compound,
                "TyreLife": int(tyre_life), "IsPitLap": bool(is_pit), "TrackStatus": status,
            })
    return rows


def make_overlay() -> dict:
    fps, seconds, start_lap = 4, 30, 10
    frames = []
    for k in range(fps * seconds):
        t = k / fps
        lap = start_lap + int(t // 3)  # 3 s per lap in the synthetic clip
        flag = "SC" if lap in SC_LAPS else "GREEN"
        boxes = []
        for i, (code, _, _) in enumerate(DRIVERS[:6]):
            phase = (t / 8.0 + i / 6.0) % 1.0
            x = 0.08 + 0.72 * phase
            y = 0.45 + 0.18 * math.sin(2 * math.pi * (phase + i * 0.13))
            boxes.append({"driver": code, "x": round(x, 4), "y": round(y, 4), "w": 0.12, "h": 0.1,
                          "gap_ahead_s": None if i == 0 else round(0.8 + 0.35 * i, 2)})
        frames.append({"t": round(t, 2), "lap": lap, "flag": flag, "boxes": boxes})
    return {"clip_id": CLIP_ID, "fps": fps, "is_demo": True,
            "note": "SYNTHETIC overlay for the demo bundle. Not derived from any real footage.",
            "frames": frames}


DEMO_RULES_TEXT = """ARTICLE D5: Safety vehicle (synthetic example)
D5.1 SYNTHETIC EXAMPLE: The safety vehicle is deployed when the track is unsafe for racing.
D5.2 SYNTHETIC EXAMPLE: While the safety vehicle is on track, cars must keep their position and may not overtake.
D5.3 SYNTHETIC EXAMPLE: Cars may enter the pit lane while the safety vehicle is deployed.
ARTICLE D6: Pit lane (synthetic example)
D6.1 SYNTHETIC EXAMPLE: A fixed speed limit applies in the pit lane for the whole event.
D6.2 SYNTHETIC EXAMPLE: A car that leaves the pit lane must join the track without endangering other cars.
ARTICLE D7: Tyres (synthetic example)
D7.1 SYNTHETIC EXAMPLE: Each driver must use at least two different dry tyre compounds in a dry race.
D7.2 SYNTHETIC EXAMPLE: A driver who starts a wet race on wet tyres is not required to change compound.
ARTICLE D8: Flags (synthetic example)
D8.1 SYNTHETIC EXAMPLE: A yellow flag means danger ahead and overtaking is not allowed in that zone.
"""


def make_rules() -> list[dict]:
    """A FICTIONAL rules corpus so retrieval works without any real regulation text."""
    from dataclasses import asdict

    from vista.copilot.rules import chunk_regulations

    return [asdict(c) for c in chunk_regulations(DEMO_RULES_TEXT, 2099, synthetic=True)]


def make_eval_run() -> dict:
    """A SYNTHETIC evaluation run. Values are random draws and carry no information about any system."""
    rng = np.random.default_rng(11)
    n = 240
    systems = [("A", "LLM only"), ("B", "+ rules retrieval"), ("C", "+ prediction tools"),
               ("D", "+ video state"), ("E", "Rule-based, no LLM")]
    rows = []
    for config, system in systems:
        p = float(rng.uniform(0.07, 0.20))
        half = 1.96 * math.sqrt(p * (1 - p) / n)
        rows.append({"config": config, "system": system, "error_rate": round(p, 4),
                     "ci_low": round(max(0.0, p - half), 4), "ci_high": round(p + half, 4), "n": n})
    shares = rng.dirichlet(np.ones(4))
    names = ["State extraction", "Rule grounding", "Tool arithmetic", "Unsupported claim"]
    return {
        "id": "demo-run", "title": "SYNTHETIC demo run (not results)", "is_demo": True,
        "note": "Random numbers generated by scripts/make_demo_bundle.py so the screen has something to show. "
                "They say nothing about any system.",
        "n_questions": n, "metric": "Error rate (lower is better), Wald 95% interval",
        "rows": rows,
        "error_analysis": [{"category": c, "share": round(float(s), 4)} for c, s in zip(names, shares, strict=True)],
        "failures": [{"id": f"F-{i + 1:03d}", "title": f"Synthetic failure example {i + 1}",
                      "detail": "Placeholder text. Real failure cases come from the evaluation harness."}
                     for i in range(3)],
    }


def main() -> None:
    rng = np.random.default_rng(7)
    (OUT / "laps").mkdir(parents=True, exist_ok=True)
    (OUT / "overlay").mkdir(parents=True, exist_ok=True)
    (OUT / "eval").mkdir(parents=True, exist_ok=True)
    (OUT / "rules").mkdir(parents=True, exist_ok=True)
    races = [{
        "id": RACE_ID, "name": "Demo Grand Prix (synthetic)", "year": 2099, "laps": N_LAPS,
        "drivers": len(DRIVERS), "source": "synthetic", "is_demo": True,
        "clips": [{"id": CLIP_ID, "title": "Synthetic overlay clip", "start_lap": 10, "end_lap": 20,
                   "duration_s": 30.0}],
    }]
    (OUT / "races.json").write_text(json.dumps(races, indent=2) + "\n", encoding="utf-8")
    (OUT / "laps" / f"{RACE_ID}.json").write_text(json.dumps(make_laps(rng)) + "\n", encoding="utf-8")
    (OUT / "overlay" / f"{CLIP_ID}.json").write_text(json.dumps(make_overlay()) + "\n", encoding="utf-8")
    (OUT / "rules" / "demo_rules.json").write_text(json.dumps(make_rules(), indent=2) + "\n", encoding="utf-8")
    (OUT / "eval" / "demo-run.json").write_text(json.dumps(make_eval_run(), indent=2) + "\n", encoding="utf-8")
    (OUT / "README.md").write_text(
        "# Demo bundle (SYNTHETIC)\n\nEverything here is generated by `scripts/make_demo_bundle.py` with a fixed\n"
        "seed. Drivers, teams, lap times and overlays are fictional and are **not** real Formula 1 data or\n"
        "footage. It exists so the app runs for anyone who clones the repo.\n", encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

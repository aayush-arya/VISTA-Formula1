"""Loaders, report writing and the run_eval script. SYNTHETIC lap tables, offline stand-ins."""
import importlib.util
import json
import sys
from pathlib import Path

import pytest

from eval_helpers import pool
from vista.evaluation.ablations import EvalSettings
from vista.evaluation.loaders import holdout_race, load_laps, load_provider
from vista.evaluation.report import format_table, write_run
from vista.evaluation.runner import RunInputs, run_evaluation

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture()
def laps_dir(tmp_path):
    d = tmp_path / "laps"
    d.mkdir()
    for race, df in pool(3).items():
        (d / f"{race}.json").write_text(df.drop(columns="RaceId").to_json(orient="records"), encoding="utf-8")
    return d


def load_script():
    spec = importlib.util.spec_from_file_location("run_eval", ROOT / "scripts" / "run_eval.py")
    mod = importlib.util.module_from_spec(spec)  # type: ignore[arg-type]
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


def test_load_laps_adds_the_race_id_from_the_file_name(laps_dir):
    laps = load_laps(laps_dir)
    assert sorted(laps) == ["2099_Test_GP_1", "2099_Test_GP_2", "2099_Test_GP_3"]
    assert (laps["2099_Test_GP_2"]["RaceId"] == "2099_Test_GP_2").all()


def test_empty_directory_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_laps(tmp_path)


def test_holdout_is_read_from_the_races_config(tmp_path):
    f = tmp_path / "races.yaml"
    f.write_text("holdout_race_id: 2023_British_Grand_Prix\n", encoding="utf-8")
    assert holdout_race(f) == "2023_British_Grand_Prix"
    assert holdout_race(tmp_path / "missing.yaml") is None
    f.write_text("holdout_race_id: null\n", encoding="utf-8")
    assert holdout_race(f) is None


def test_provider_factory_is_loaded_from_a_dotted_path(tmp_path, monkeypatch):
    (tmp_path / "my_adapter.py").write_text(
        "from vista.copilot.provider import ScriptedProvider\n"
        "def make():\n    return ScriptedProvider([])\n"
        "def broken():\n    return object()\n", encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))
    assert load_provider("my_adapter:make").name
    with pytest.raises(TypeError):
        load_provider("my_adapter:broken")
    with pytest.raises(ValueError):
        load_provider("no_colon")
    with pytest.raises(AttributeError):
        load_provider("my_adapter:missing")


def test_write_run_and_table(tmp_path):
    laps = pool(3)
    races = list(laps)
    res = run_evaluation(RunInputs(laps, races[:2], races[2]), EvalSettings(per_kind=4, n_boot=100), run_id="t")
    summary_path, records_path = write_run(res, tmp_path)
    assert json.loads(summary_path.read_text(encoding="utf-8"))["id"] == "t"
    lines = records_path.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == len(res.records) and json.loads(lines[0])["config"] == "A"
    table = format_table(res.summary)
    assert "reference" in table and "say nothing about any language model" in table


def test_script_refuses_the_held_out_race_and_runs_a_dev_run(laps_dir, tmp_path, monkeypatch, capsys):
    races_yaml = tmp_path / "races.yaml"
    races_yaml.write_text("holdout_race_id: 2099_Test_GP_3\n", encoding="utf-8")
    eval_yaml = tmp_path / "eval.yaml"
    eval_yaml.write_text("per_kind: 4\nn_boot: 100\n", encoding="utf-8")
    base = ["run_eval", "--laps-dir", str(laps_dir), "--races-config", str(races_yaml),
            "--config", str(eval_yaml), "--out", str(tmp_path / "out"), "--synthetic"]
    script = load_script()

    monkeypatch.setattr(sys, "argv", [*base, "--races", "2099_Test_GP_3"])
    assert script.main() == 2 and "held-out" in capsys.readouterr().err

    monkeypatch.setattr(sys, "argv", base)
    assert script.main() == 0
    out = json.loads((tmp_path / "out" / "dev-s42-offline.json").read_text(encoding="utf-8"))
    assert out["races"] == ["2099_Test_GP_1", "2099_Test_GP_2"] and out["holdout_used"] is False

    monkeypatch.setattr(sys, "argv", [*base, "--final"])
    assert script.main() == 0
    final = json.loads((tmp_path / "out" / "final-s42-offline.json").read_text(encoding="utf-8"))
    assert final["races"] == ["2099_Test_GP_3"] and final["holdout_used"] is True
    assert "REMINDER" in capsys.readouterr().out


def test_unknown_race_is_reported(laps_dir, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["run_eval", "--laps-dir", str(laps_dir),
                                       "--races-config", str(tmp_path / "none.yaml"),
                                       "--races", "nope", "--out", str(tmp_path / "o")])
    assert load_script().main() == 2 and "unknown races" in capsys.readouterr().err


class _QuotaProvider:
    name, is_mock = "quota-test", False

    def complete(self, messages, tools):
        from vista.copilot.provider import QuotaExhaustedError
        raise QuotaExhaustedError("daily quota reached")


def quota_factory():
    return _QuotaProvider()


def test_a_daily_quota_stop_exits_with_code_3_and_tells_the_user_how_to_resume(
    laps_dir, tmp_path, capsys, monkeypatch
):
    monkeypatch.syspath_prepend(str(Path(__file__).parent))
    mod = load_script()
    monkeypatch.setattr(sys, "argv", [
        "run_eval", "--laps-dir", str(laps_dir), "--races-config", str(tmp_path / "none.yaml"),
        "--out", str(tmp_path / "out"), "--per-kind", "2",
        "--provider", "test_eval_cli:quota_factory",
    ])
    assert mod.main() == 3
    err = capsys.readouterr().err
    assert "Run the same command again" in err and "midnight Pacific" in err

import importlib.util
from pathlib import Path

_spec = importlib.util.spec_from_file_location(
    "check_commit_msg", Path(__file__).parents[1] / "scripts" / "hooks" / "check_commit_msg.py"
)
assert _spec and _spec.loader
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)


def test_accepts_conventional_commit():
    assert hook.check("feat(data): add openf1 adapter") == []


def test_rejects_free_form_subject():
    assert hook.check("updated stuff")


def test_rejects_attribution_trailer():
    assert hook.check("chore: tidy\n\nCo-Authored-By: Someone <a@b.c>")


def test_rejects_locally_configured_terms(tmp_path, monkeypatch):
    terms = tmp_path / "terms"
    terms.write_text("secret-tool\n", encoding="utf-8")
    monkeypatch.setattr(hook, "LOCAL_TERMS_FILE", terms)
    assert hook.check("chore: use Secret-Tool for x")
    assert hook.check("chore: tidy imports") == []

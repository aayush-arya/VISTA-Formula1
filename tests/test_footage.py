"""Footage manifest tests. Every 'video' here is a few placeholder bytes written to a temp folder;
no real footage is used, and nothing from this folder is ever committed."""
import json
import logging

import pytest

from vista.data.footage import FootageClip, clip_path, load_manifest

GOOD = {
    "id": "monza-10-12", "race_id": "2023_Italian_Grand_Prix", "title": "Monza, laps 10-12",
    "file": "monza-10-12.mp4", "start_lap": 10, "end_lap": 12, "lap_starts_s": [0.0, 91.5, 183.2],
}


def write(tmp_path, clips):
    (tmp_path / "manifest.json").write_text(json.dumps({"clips": clips}), encoding="utf-8")


def test_a_valid_manifest_loads(tmp_path):
    write(tmp_path, [GOOD | {"duration_s": 275.0, "source_note": "held under a personal licence"}])
    [clip] = load_manifest(tmp_path)
    assert clip.id == "monza-10-12" and clip.duration_s == 275.0
    assert clip.lap_starts_s == [0.0, 91.5, 183.2] and clip.media_type == "video/mp4"


def test_no_manifest_means_no_footage(tmp_path):
    assert load_manifest(tmp_path) == []
    assert load_manifest(tmp_path / "missing") == []


@pytest.mark.parametrize("text", ["not json", '{"clips": 3}', '{"nope": []}', "[]"])
def test_an_unreadable_manifest_is_ignored_not_fatal(tmp_path, caplog, text):
    (tmp_path / "manifest.json").write_text(text, encoding="utf-8")
    with caplog.at_level(logging.WARNING):
        assert load_manifest(tmp_path) == []
    assert "ignoring unreadable footage manifest" in caplog.text


@pytest.mark.parametrize("bad", [
    {"id": "../x"}, {"id": "has space"}, {"file": "../escape.mp4"}, {"file": "sub/dir.mp4"},
    {"file": "C:\\clip.mp4"}, {"file": "clip.avi"}, {"file": ".."}, {"end_lap": 9},
    {"lap_starts_s": [0.0, 1.0]}, {"lap_starts_s": [0.0, 5.0, 5.0]},
    {"lap_starts_s": [-1.0, 5.0, 9.0]}, {"duration_s": 0}, {"start_lap": 0},
])
def test_a_bad_entry_is_rejected(bad):
    with pytest.raises(ValueError):
        FootageClip(**(GOOD | bad))


def test_one_bad_entry_does_not_hide_the_good_ones(tmp_path, caplog):
    write(tmp_path, [GOOD, GOOD | {"id": "bad", "file": "../x.mp4"}, GOOD | {"id": "second"}, GOOD])
    with caplog.at_level(logging.WARNING):
        clips = load_manifest(tmp_path)
    assert [c.id for c in clips] == ["monza-10-12", "second"]  # the repeated id is dropped too
    assert "skipping footage manifest entry 1" in caplog.text
    assert "duplicate footage clip id" in caplog.text


def test_clip_path_needs_the_file_to_exist(tmp_path):
    clip = FootageClip(**GOOD)
    assert clip_path(tmp_path, clip) is None
    (tmp_path / "monza-10-12.mp4").write_bytes(b"PLACEHOLDER BYTES, NOT A VIDEO")
    assert clip_path(tmp_path, clip) == (tmp_path / "monza-10-12.mp4").resolve()


def test_webm_is_supported():
    assert FootageClip(**(GOOD | {"file": "a.webm"})).media_type == "video/webm"

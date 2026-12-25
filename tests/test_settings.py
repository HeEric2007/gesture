import json

import pytest

from gesture.settings import CHOICES, RANGES, Settings, load, save


def test_settings_survive_a_restart(tmp_path):
    path = tmp_path / "folder" / "settings.json"
    changed = Settings(fist="next_song", volume_per_circle=0.1, show_messages=False)
    save(changed, path)
    assert load(path) == changed
    assert [file.name for file in path.parent.iterdir()] == ["settings.json"]


@pytest.mark.parametrize("text", ["", "{broken", "[]", "null"])
def test_a_damaged_file_gives_the_defaults(tmp_path, text):
    path = tmp_path / "settings.json"
    path.write_text(text)
    assert load(path) == Settings()


def test_a_missing_file_gives_the_defaults(tmp_path):
    assert load(tmp_path / "none.json") == Settings()


@pytest.mark.parametrize(
    "bad",
    [
        {"fist": "explode"},
        {"fist": 3},
        {"fist": ["none"]},
        {"volume_per_circle": 5},
        {"volume_per_circle": True},
        {"hold_seconds": "long"},
        {"hold_seconds": float("nan")},
        {"show_messages": "yes"},
        {"from_a_newer_version": 1},
    ],
)
def test_only_invalid_values_are_ignored(tmp_path, bad):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"three": "next_tab"} | bad))
    assert load(path) == Settings(three="next_tab")


def test_defaults_are_valid_choices():
    for name, choices in CHOICES.items():
        assert getattr(Settings(), name) in choices
    for name, (low, high) in RANGES.items():
        assert low <= getattr(Settings(), name) <= high

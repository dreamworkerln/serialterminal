import json
from pathlib import Path

import pytest

from serialterminal import ui_settings


def test_missing_settings_default_to_terminal_mouse_without_creating_file(tmp_path):
    path = tmp_path / "serialterminal.json"
    assert ui_settings.load_mouse_capture(path) is False
    assert not path.exists()


@pytest.mark.parametrize("enabled", [False, True])
def test_saved_setting_roundtrip_preserves_other_keys(tmp_path, enabled):
    path = tmp_path / "serialterminal.json"
    path.write_text(json.dumps({"other": {"value": "текст"}}))
    ui_settings.save_mouse_capture(path, enabled)
    assert ui_settings.load_mouse_capture(path) is enabled
    assert json.loads(path.read_text()) == {"mouse_capture": enabled, "other": {"value": "текст"}}
    assert not list(tmp_path.glob("*.tmp"))


@pytest.mark.parametrize("enabled", [False, True])
def test_identical_save_does_not_replace_file(tmp_path, monkeypatch, enabled):
    path = tmp_path / "serialterminal.json"
    ui_settings.save_mouse_capture(path, enabled)
    def unexpected(*args):
        raise AssertionError("unchanged config must not be written")
    monkeypatch.setattr(ui_settings.os, "replace", unexpected)
    ui_settings.save_mouse_capture(path, enabled)


@pytest.mark.parametrize("content", ["{broken", "[]", '{"mouse_capture": 1}',
                                     '{"mouse_capture": "false"}', '{"mouse_capture": null}'])
def test_invalid_setting_is_rejected_without_modification(tmp_path, content):
    path = tmp_path / "serialterminal.json"
    path.write_text(content)
    with pytest.raises(ValueError):
        ui_settings.load_mouse_capture(path)
    assert path.read_text() == content


def test_failed_replace_preserves_previous_file_and_removes_temp(tmp_path, monkeypatch):
    path = tmp_path / "serialterminal.json"
    ui_settings.save_mouse_capture(path, False)
    original = path.read_bytes()
    def fail(*args):
        raise OSError("disk error")
    monkeypatch.setattr(ui_settings.os, "replace", fail)
    with pytest.raises(OSError, match="disk error"):
        ui_settings.save_mouse_capture(path, True)
    assert path.read_bytes() == original
    assert not list(tmp_path.glob("*.tmp"))


def test_malformed_json_is_not_overwritten_by_save(tmp_path):
    path = tmp_path / "serialterminal.json"
    path.write_text("{unfinished")
    with pytest.raises(ValueError):
        ui_settings.save_mouse_capture(path, True)
    assert path.read_text() == "{unfinished"


def test_settings_path_is_next_to_source_program_not_working_directory(tmp_path, monkeypatch):
    expected = Path(ui_settings.__file__).resolve().parents[2] / "serialterminal.json"
    monkeypatch.chdir(tmp_path)
    assert ui_settings.settings_path() == expected


@pytest.mark.parametrize("value", [0, 1, "false", None])
def test_save_rejects_non_boolean_value(tmp_path, value):
    with pytest.raises(ValueError):
        ui_settings.save_mouse_capture(tmp_path / "serialterminal.json", value)

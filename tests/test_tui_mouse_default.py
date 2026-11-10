from serialterminal import tui as tui_module


def test_terminal_mouse_mode_is_default_and_f8_can_enable_capture(monkeypatch, tmp_path):
    monkeypatch.setattr(tui_module, "settings_path", lambda: tmp_path / "serialterminal.json")
    def fake_base_init(self, *args, **kwargs):
        del args, kwargs
        self.mouse_capture = True

    calls: list[bool] = []

    def fake_set_mouse_capture(self, enabled: bool):
        calls.append(enabled)
        self.mouse_capture = enabled

    monkeypatch.setattr(tui_module._core.TerminalTui, "__init__", fake_base_init)
    monkeypatch.setattr(
        tui_module._core.TerminalTui,
        "_set_mouse_capture",
        fake_set_mouse_capture,
    )

    tui = tui_module.TerminalTui()
    assert tui.mouse_capture is False
    assert tui._startup_mouse_mode_pending is True

    # Base run() asks for capture at startup; the public TUI suppresses only that
    # first request so terminal selection and RMB work without Shift immediately.
    tui._set_mouse_capture(True)
    assert calls == [False]
    assert tui.mouse_capture is False
    assert tui._startup_mouse_mode_pending is False

    # The next request is the normal F8 toggle and must still enable curses mouse.
    tui._set_mouse_capture(True)
    assert calls == [False, True]
    assert tui.mouse_capture is True


def _stub_ui(monkeypatch, tmp_path):
    from types import SimpleNamespace
    def fake_init(self, *args, **kwargs):
        self.mouse_capture = True
        self.status = ""
        self._application_error = False
        self._profile_prefix_pending = False
    monkeypatch.setattr(tui_module._core.TerminalTui, "__init__", fake_init)
    monkeypatch.setattr(tui_module, "settings_path", lambda: tmp_path / "serialterminal.json")
    monkeypatch.setattr(tui_module._core, "report_exception", lambda *args: None)
    calls = []
    monkeypatch.setattr(tui_module._core.curses, "mousemask", lambda mask: calls.append(mask))
    def create():
        ui = tui_module.TerminalTui()
        ui._file_window = lambda: SimpleNamespace(
            confirmation_id=None, handle_key=lambda *args: (False, None),
        )
        ui._file_snapshot = lambda: None
        ui._voice_local_active = lambda: False
        return ui
    return create, calls


def test_real_f8_action_persists_both_choices_and_startup_does_not_write(monkeypatch, tmp_path):
    import json
    create, calls = _stub_ui(monkeypatch, tmp_path)
    path = tmp_path / "serialterminal.json"
    first = create()
    first._set_mouse_capture(True)
    assert not path.exists() and not first.mouse_capture
    first._run_key_action(None, tui_module._core.curses.KEY_F8, 10)
    assert first.mouse_capture and json.loads(path.read_text()) == {"mouse_capture": True}
    assert "Mouse capture ON" in first.status
    before = path.stat().st_mtime_ns
    second = create()
    assert second.mouse_capture
    second._set_mouse_capture(True)
    assert second.mouse_capture and path.stat().st_mtime_ns == before
    second._run_key_action(None, tui_module._core.curses.KEY_F8, 10)
    assert not second.mouse_capture and json.loads(path.read_text()) == {"mouse_capture": False}
    assert "Mouse capture OFF" in second.status
    third = create()
    third._set_mouse_capture(True)
    assert not third.mouse_capture and calls[-1] == 0


def test_f8_save_error_keeps_active_mode_and_reports_failure(monkeypatch, tmp_path):
    from serialterminal import ui_settings
    create, _calls = _stub_ui(monkeypatch, tmp_path)
    ui = create()
    ui._set_mouse_capture(True)
    def fail(*args):
        raise PermissionError("read-only program directory")
    monkeypatch.setattr(ui_settings.os, "replace", fail)
    ui._run_key_action(None, tui_module._core.curses.KEY_F8, 10)
    assert ui.mouse_capture is True
    assert ui._application_error and ui.status.startswith("ERROR:")
    assert "not saved" in ui.status
    assert not (tmp_path / "serialterminal.json").exists()
    assert not list(tmp_path.glob("*.tmp"))


def test_bad_settings_are_reported_and_not_rewritten_at_startup(monkeypatch, tmp_path):
    create, _calls = _stub_ui(monkeypatch, tmp_path)
    path = tmp_path / "serialterminal.json"
    path.write_text('{"mouse_capture": "yes"}')
    original = path.read_bytes()
    ui = create()
    assert not ui.mouse_capture and ui._application_error
    ui._set_mouse_capture(True)
    assert not ui.mouse_capture and path.read_bytes() == original

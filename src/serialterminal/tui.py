from __future__ import annotations

from . import tui_core as _core
from .ui_settings import load_mouse_capture, save_mouse_capture, settings_path


for _name, _value in vars(_core).items():
    if not _name.startswith("__"):
        globals()[_name] = _value


class TerminalTui(_core.TerminalTui):
    """TUI with controller recovery status and a persistent mouse preference."""

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        # Первый startup-вызов base run() запрашивает capture=True; применяем
        # вместо него сохранённый выбор. Отсутствующий конфиг оставляет обычный
        # terminal selection/RMB. Сам startup ничего не записывает на диск.
        self._mouse_settings_path = settings_path()
        self.mouse_capture = False
        try:
            self.mouse_capture = load_mouse_capture(self._mouse_settings_path)
        except (OSError, ValueError) as exc:
            self._report_application_error(exc, "read TUI mouse settings")
        self._startup_mouse_mode_pending = True

    def _set_mouse_capture(self, enabled: bool) -> None:
        if self._startup_mouse_mode_pending:
            self._startup_mouse_mode_pending = False
            super()._set_mouse_capture(self.mouse_capture)
            return
        super()._set_mouse_capture(enabled)
        try:
            save_mouse_capture(self._mouse_settings_path, enabled)
        except (OSError, ValueError) as exc:
            # Выбранный режим действует даже при отказе persistence; штатный
            # action error path сообщает, что сохранение не выполнено.
            raise OSError(f"F8 mode changed but not saved: {self._mouse_settings_path}: {exc}") from exc

    def _controller_status_line(self) -> str | None:
        adapter = getattr(self, "_binary_adapter", None)
        reader = getattr(adapter, "controller_status", None)
        if not callable(reader):
            return None
        snapshot = reader()
        state = str(snapshot.get("state", "")).lower()
        if not state or state == "ready":
            return None
        epoch = snapshot.get("epoch", "?")
        generation = snapshot.get("connection_generation", "?")
        return (
            f" Controller {state} | epoch {epoch} | "
            f"transport generation {generation}"
        )

    def _file_status_lines(self, width: int, *, snapshot=_core._SNAPSHOT_UNSET) -> tuple[str, ...]:
        lines = super()._file_status_lines(width, snapshot=snapshot)
        controller = self._controller_status_line()
        if controller is None:
            return lines
        return (controller, *lines)


def run_terminal_tui(
    *,
    transport: _core.Transport,
    log_path: str,
    line_ending: str,
    reconnect_delay: float,
    selector,
    profile: _core.TerminalProfile,
    receive_dir: str | None = None,
    log_base64: bool = False,
    codec2_sdk_dir: str | None = None,
    voice_temp_dir: str | None = None,
) -> int:
    tui = TerminalTui(
        transport=transport,
        log_path=log_path,
        line_ending=line_ending,
        reconnect_delay=reconnect_delay,
        selector=selector,
        profile=profile,
        receive_dir=receive_dir,
        log_base64=log_base64,
        codec2_sdk_dir=codec2_sdk_dir,
        voice_temp_dir=voice_temp_dir,
    )
    _core.curses.wrapper(tui.run)
    return 0


del _name, _value

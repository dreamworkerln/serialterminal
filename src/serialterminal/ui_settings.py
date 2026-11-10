from __future__ import annotations

import json
import os
from pathlib import Path
import sys
import tempfile


def settings_path() -> Path:
    package = Path(__file__).resolve().parent
    # При запуске из исходников конфиг лежит у launcher, независимо от cwd.
    # У установленного console script используется каталог самого executable.
    source_root = package.parent.parent
    if package.parent.name == "src" and (source_root / "serialterminal.py").is_file():
        return source_root / "serialterminal.json"
    return Path(sys.argv[0]).resolve().parent / "serialterminal.json"


def _read(path: Path) -> dict:
    try:
        with path.open(encoding="utf-8") as stream:
            value = json.load(stream)
    except FileNotFoundError:
        return {}
    if not isinstance(value, dict):
        raise ValueError(f"TUI settings must be a JSON object: {path}")
    return value


def load_mouse_capture(path: Path) -> bool:
    value = _read(path).get("mouse_capture", False)
    if not isinstance(value, bool):
        raise ValueError(f"mouse_capture must be true or false: {path}")
    return value


def save_mouse_capture(path: Path, enabled: bool) -> None:
    if not isinstance(enabled, bool):
        raise ValueError("mouse_capture must be bool")
    data = _read(path)
    if data.get("mouse_capture") is enabled:
        return
    data["mouse_capture"] = enabled
    temporary: Path | None = None
    try:
        # Не обрезаем действующий конфиг: replace публикует только полностью
        # записанный файл. Неизвестные настройки того же JSON сохраняются.
        with tempfile.NamedTemporaryFile(
            mode="w", encoding="utf-8", dir=path.parent,
            prefix=f".{path.name}.", suffix=".tmp", delete=False,
        ) as stream:
            temporary = Path(stream.name)
            json.dump(data, stream, ensure_ascii=False, indent=2)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    finally:
        if temporary is not None:
            temporary.unlink(missing_ok=True)

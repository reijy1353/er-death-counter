"""Which app is in front, should the box be visible right now, and the icon for our windows."""
from __future__ import annotations

import ctypes
import os
import tkinter as tk
from ctypes import wintypes
from datetime import date
from pathlib import Path

import psutil

from .memory import GAME_EXE

# New picture = new file name: Windows keeps showing the old one for a name it knows.
ICON_FILE = Path(__file__).resolve().parent.parent / "extras" / "derpy.ico"
CHRISTMAS_ICON = ICON_FILE.with_name("derpy-christmas.ico")


def icon_for(day: date) -> Path:
    """The skull wears a Santa hat from December 1 to January 6."""
    christmas = day.month == 12 or (day.month == 1 and day.day <= 6)
    return CHRISTMAS_ICON if christmas else ICON_FILE


def set_icon(root: tk.Tk, path: Path | None = None, today: date | None = None) -> None:
    try:
        root.iconbitmap(str(path or icon_for(today or date.today())))
    except tk.TclError:
        pass  # no icon file: the default one is fine


def foreground_app() -> str | None:
    """"game", "self" (our box or a popup), "other", or None if Windows can't say."""
    user32 = ctypes.windll.user32
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return None
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid))
    if pid.value == os.getpid():
        return "self"
    try:
        return "game" if psutil.Process(pid.value).name().lower() == GAME_EXE else "other"
    except (psutil.Error, OSError):
        return None


def should_show(only_over_game: bool, game_running: bool, front: str | None, current: bool) -> bool:
    if not only_over_game or not game_running or front in ("game", "self"):
        return True
    if front is None:  # in the middle of switching windows: don't flicker
        return current
    return False

"""Which app is in front, and should the box be visible right now?"""
from __future__ import annotations

import ctypes
import os
from ctypes import wintypes

import psutil

from .memory import GAME_EXE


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

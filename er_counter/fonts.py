"""Bundled Cinzel font (SIL Open Font License, see fonts/OFL.txt): an Elden Ring-style serif.

Windows only lets an app use a font file after registering it; FR_PRIVATE keeps it
private to this process, so nothing gets installed on the PC.
"""
from __future__ import annotations

from pathlib import Path

TITLE_FONT = "Cinzel"
FALLBACK_FONT = "Segoe UI"
_FONT_FILE = Path(__file__).with_name("fonts") / "Cinzel.ttf"
FR_PRIVATE = 0x10
_loaded: bool | None = None


def load_fonts() -> bool:
    """Register Cinzel for this process. True if it worked (call before creating widgets)."""
    global _loaded
    if _loaded is None:
        try:
            import ctypes

            _loaded = ctypes.windll.gdi32.AddFontResourceExW(str(_FONT_FILE), FR_PRIVATE, 0) > 0
        except Exception:
            _loaded = False
    return _loaded


def ui_font() -> str:
    return TITLE_FONT if load_fonts() else FALLBACK_FONT

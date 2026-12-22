"""settings.ini: read once at launch. Missing or broken values fall back to the defaults."""
from __future__ import annotations

import configparser
import math
from dataclasses import dataclass
from pathlib import Path

MIN_OPACITY, MAX_OPACITY = 0.2, 1.0

DEFAULT_TEXT = """\
; Restart the counter after changing something here.

[overlay]
; 0.2 = almost invisible, 1.0 = solid
opacity = 0.70
; yes = only show while you're in Elden Ring, no = always on top
only_over_game = yes

[bosses]
; yes = bosses are picked and saved by themselves, no = only with F7 and F8
auto_boss = yes

[backups]
; how many old copies of your counts to keep, 0 = no backups
keep = 10
"""


@dataclass
class Settings:
    opacity: float = 0.70
    only_over_game: bool = True
    auto_boss: bool = True
    backups: int = 10


def _opacity(text: str) -> float:
    value = float(text.replace(",", "."))  # "0,70" is how many countries write it
    if math.isnan(value):
        raise ValueError(text)
    return max(MIN_OPACITY, min(MAX_OPACITY, value))


def load_settings(path: Path) -> Settings:
    """Read the settings; create the file if it's missing. Never raises, never edits your file."""
    path, settings = Path(path), Settings()
    parser = configparser.ConfigParser(
        interpolation=None, strict=False, inline_comment_prefixes=(";", "#"))
    try:
        if not path.exists():
            path.write_text(DEFAULT_TEXT, encoding="utf-8")
        parser.read_string(path.read_text(encoding="utf-8-sig"))  # -sig: Notepad can add a BOM
    except (OSError, ValueError, configparser.Error):
        return settings
    try:
        settings.backups = max(0, parser.getint("backups", "keep"))
    except (ValueError, configparser.Error):
        pass
    try:
        settings.opacity = _opacity(parser.get("overlay", "opacity"))
    except (ValueError, configparser.Error):
        pass
    for name, section in (("only_over_game", "overlay"), ("auto_boss", "bosses"),
                          ("auto_boss", "overlay")):  # files from 0.3.0 only have [overlay]
        try:
            setattr(settings, name, parser.getboolean(section, name))
        except (ValueError, configparser.Error):
            pass
    return settings

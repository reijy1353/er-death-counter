"""settings.ini: broken or missing values fall back to the defaults. Only Save edits the file."""
from __future__ import annotations

import configparser
import math
import os
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

MIN_OPACITY, MIN_QUIET_OPACITY, MAX_OPACITY = 0.2, 0.1, 1.0
THEMES = ("box", "quiet")
LOOKS = ("number", "one_line", "two_lines")
MODES = ("faint", "glow", "hidden")
COLORS = {"gold": "#c8b27a", "white": "#f2efe6", "red": "#c8402f", "blue": "#9fc3dc"}

DEFAULT_TEXT = """\
; Easier: open settings.bat, pick what you like and save.
; [overlay] changes work right away. Restart the counter after changing [bosses] or [backups].

[overlay]
; box = the classic look, quiet = just text over the game
theme = box
; gold, white, red, blue, or a color code like #c8b27a
color = gold
; box only: 0.2 = almost invisible, 1.0 = solid
opacity = 0.70
; quiet only: number, one_line, two_lines
quiet_look = two_lines
; quiet only: faint, glow (faint, lights up when you die), hidden (only shows when you die)
quiet_mode = glow
; quiet only: 0.1 = almost invisible, 1.0 = solid
quiet_opacity = 0.35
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
    theme: str = "box"
    quiet_look: str = "two_lines"
    quiet_mode: str = "glow"
    quiet_opacity: float = 0.35
    color: str = "gold"


def color_code(color: str) -> str:
    """"gold" -> "#c8b27a"; codes stay as they are."""
    return COLORS.get(color, color)


def _opacity(low: float):
    def read(text: str) -> float:
        value = float(text.replace(",", "."))  # "0,70" is how many countries write it
        if math.isnan(value):
            raise ValueError(text)
        return max(low, min(MAX_OPACITY, value))
    return read


def _word(allowed: tuple[str, ...]):
    def read(text: str) -> str:
        if text.lower() not in allowed:
            raise ValueError(text)
        return text.lower()
    return read


def _color(text: str) -> str:
    text = text.lower()
    if text not in COLORS and not re.fullmatch(r"#[0-9a-f]{6}", text):
        raise ValueError(text)
    return text


def _yes_no(text: str) -> bool:
    return configparser.ConfigParser.BOOLEAN_STATES[text.lower()]


# (section, name in the file, name in Settings, how to read it)
_VALUES = (
    ("overlay", "theme", "theme", _word(THEMES)),
    ("overlay", "color", "color", _color),
    ("overlay", "opacity", "opacity", _opacity(MIN_OPACITY)),
    ("overlay", "quiet_look", "quiet_look", _word(LOOKS)),
    ("overlay", "quiet_mode", "quiet_mode", _word(MODES)),
    ("overlay", "quiet_opacity", "quiet_opacity", _opacity(MIN_QUIET_OPACITY)),
    ("overlay", "only_over_game", "only_over_game", _yes_no),
    ("bosses", "auto_boss", "auto_boss", _yes_no),
    ("overlay", "auto_boss", "auto_boss", _yes_no),  # files from 0.3.0 only have [overlay]
    ("backups", "keep", "backups", lambda text: max(0, int(text))),
)
# What the settings window can change
_SAVED = ("theme", "color", "opacity", "quiet_look", "quiet_mode", "quiet_opacity")


def _parse(text: str) -> Settings:
    """Raises configparser.Error if the file as a whole can't be read."""
    # "#" isn't a comment sign for the parser: it would eat "color = #c8b27a"
    parser = configparser.ConfigParser(interpolation=None, strict=False, inline_comment_prefixes=(";",))
    parser.read_string(text)
    settings = Settings()
    for section, key, name, read in _VALUES:
        try:
            setattr(settings, name, read(re.sub(r"\s+#.*", "", parser.get(section, key))))
        except (ValueError, KeyError, configparser.Error):
            pass
    return settings


def load_settings(path: Path) -> Settings:
    """Read the settings; create the file if it's missing. Never raises, never edits your file."""
    path = Path(path)
    try:
        if not path.exists():
            path.write_text(DEFAULT_TEXT, encoding="utf-8")
        return _parse(path.read_text(encoding="utf-8-sig"))  # -sig: Notepad can add a BOM
    except (OSError, ValueError, configparser.Error):
        return Settings()


def _default_lines(key: str) -> list[str]:
    """The setting's comment and line from DEFAULT_TEXT."""
    lines = DEFAULT_TEXT.splitlines()
    at = next(i for i, line in enumerate(lines) if line.startswith(f"{key} ="))
    return lines[at - 1:at + 1]


def _put(lines: list[str], key: str, value: str | None) -> None:
    """Change key in [overlay], or add it there. value None = only add it if it's missing."""
    section, end, found = None, None, False
    for i, line in enumerate(lines):
        header = re.match(r"\[(.+)\]", line)
        if header:
            section = header[1]
        if section != "overlay":
            continue
        if line.strip():
            end = i + 1  # new settings go after the last line that isn't empty
        match = re.match(rf"({key}\s*[=:]\s*)(.*?)(\s+[;#].*)?$", line, re.IGNORECASE)
        if match:
            found = True
            if value is not None:
                lines[i] = match[1] + value + (match[3] or "")
    if found:
        return
    if end is None:
        lines += ["", "[overlay]"]
        end = len(lines)
    comment, default = _default_lines(key)
    lines[end:end] = [comment, default if value is None else f"{key} = {value}"]


def _edit(text: str, settings: Settings) -> str:
    """text with the window's settings in it. Lines that already say the right thing stay."""
    now = _parse(text)
    newline = "\r\n" if "\r\n" in text else "\n"
    lines = text.splitlines()
    for key in _SAVED:
        value = getattr(settings, key)
        written = f"{value:.2f}" if isinstance(value, float) else value
        _put(lines, key, None if value == getattr(now, key) else written)
    return newline.join(lines) + newline


def _same_look(text: str, settings: Settings) -> bool:
    saved = _parse(text)
    return all(getattr(saved, key) == getattr(settings, key) for key in _SAVED)


def _fresh(settings: Settings, old: Settings) -> str:
    """A new file with the look from settings and the rest from old."""
    text = DEFAULT_TEXT
    for key, value in (("only_over_game", "yes" if old.only_over_game else "no"),
                       ("auto_boss", "yes" if old.auto_boss else "no"), ("keep", old.backups)):
        text = re.sub(rf"^{key} = .*$", f"{key} = {value}", text, flags=re.MULTILINE)
    return _edit(text.replace("\n", os.linesep), settings)


def save_settings(path: Path, settings: Settings) -> bool:
    """Write the look into the file, keeping comments and everything else. Raises OSError.
    True = the file was too broken to edit: it's in settings.ini.bak now and a new one was made."""
    path = Path(path)
    text, replaced = None, False
    old = load_settings(path) if path.exists() else Settings()
    if path.exists():
        try:
            text = _edit(path.read_bytes().decode("utf-8-sig"), settings)
            if not _same_look(text, settings):
                text = None
        except (ValueError, configparser.Error):
            text = None
        if text is None:
            shutil.copy2(path, path.with_name(path.name + ".bak"))
            replaced = True
    if text is None:
        text = _fresh(settings, old)
    temp = path.with_name(path.name + ".tmp")
    try:
        temp.write_bytes(text.encode("utf-8"))
        os.replace(temp, path)  # the counter never sees a half-written file
    finally:
        temp.unlink(missing_ok=True)
    return replaced

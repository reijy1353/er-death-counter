"""What play.bat runs: starts the counter and the game. Asks once what starts your game.
Run with: python -m er_counter.play"""
from __future__ import annotations

import ctypes
import os
import subprocess
import sys
import tkinter as tk
from datetime import date
from pathlib import Path
from tkinter import filedialog, messagebox

from .memory import game_running
from .settings import load_settings, save_launcher
from .window import CHRISTMAS_ICON, ICON_FILE, icon_for, set_icon

ROOT = Path(__file__).resolve().parent.parent
SETTINGS_FILE = ROOT / "settings.ini"
TITLE = "ER Death Counter"
ANTICHEAT_EXE = "start_protected_game.exe"
FILE_TYPES = [("Launchers", "*.exe *.bat *.cmd"), ("All files", "*.*")]
HOW_TO_PICK = ("Pick the file you start the game with. With a mod, that's the mod's own launcher. "
               "Pick the file itself, not a shortcut to it.\n\n"
               "It has to be the offline one: the counter can't read deaths while EasyAntiCheat is on.")

SHORTCUT_NAMES = {"both": "ELDEN RING + Death Counter.lnk", "counter": "Death Counter.lnk",
                  "game": "ELDEN RING (no counter).lnk"}

# Shell.Application, because WScript.Shell fails on letters like ș in a path.
# Paths go in as variables, so quotes and $ in them can't break the command.
SHORTCUT_SCRIPT = """
$ErrorActionPreference = 'Stop'
[IO.File]::WriteAllBytes($env:ER_LINK, @())
$folder = (New-Object -ComObject Shell.Application).Namespace([IO.Path]::GetDirectoryName($env:ER_LINK))
$l = $folder.ParseName([IO.Path]::GetFileName($env:ER_LINK)).GetLink
$l.Path = $env:ER_TARGET
$l.WorkingDirectory = $env:ER_FOLDER
if ($env:ER_ICON) { $l.SetIconLocation($env:ER_ICON, 0) }
$l.Save()
"""

ICON_SCRIPT = """
$ErrorActionPreference = 'Stop'
foreach ($path in $env:ER_LINKS -split '\\|') {
  $folder = (New-Object -ComObject Shell.Application).Namespace([IO.Path]::GetDirectoryName($path))
  $l = $folder.ParseName([IO.Path]::GetFileName($path)).GetLink
  $l.SetIconLocation($env:ER_ICON, 0)
  $l.Save()
}
"""
OUR_ICONS = (ICON_FILE, CHRISTMAS_ICON, ICON_FILE.with_name("icon.ico"))  # icon.ico: 0.7.0 and 0.7.1


def ask_launcher(parent: tk.Tk, current: str = "") -> str | None:
    """The file you picked, or None if you cancelled."""
    folder = Path(current).parent
    while True:
        picked = filedialog.askopenfilename(parent=parent, title="What do you start the game with?",
                                            filetypes=FILE_TYPES,
                                            initialdir=folder if current and folder.is_dir() else None)
        if not picked:
            return None
        if Path(picked).name.lower() != ANTICHEAT_EXE:
            return str(Path(picked))
        messagebox.showwarning(TITLE, f"{ANTICHEAT_EXE} turns EasyAntiCheat on, and then the counter "
                               "can't read your deaths. Pick another file.", parent=parent)


def shortcut_path(kind: str = "both") -> Path:
    """Asks Windows where the desktop is: OneDrive can move it."""
    folder = ctypes.create_unicode_buffer(260)
    if ctypes.windll.shell32.SHGetFolderPathW(None, 0x10, None, 0, folder):  # 0x10 = the desktop
        raise OSError("Windows can't find the desktop")
    return Path(folder.value) / SHORTCUT_NAMES[kind]


def make_shortcut(kind: str = "both", launcher: str = "") -> bool:
    """Put a shortcut on the desktop; "game" needs the launcher. False = there already is one.
    Raises OSError."""
    link = shortcut_path(kind)
    if link.exists():
        return False
    if kind == "game":
        target = Path(launcher)
        icon = launcher if target.suffix.lower() == ".exe" else ""  # a .bat has no icon of its own
    else:
        target, icon = ROOT / ("play.bat" if kind == "both" else "run.bat"), str(icon_for(date.today()))
    names = {"ER_LINK": str(link), "ER_TARGET": str(target), "ER_FOLDER": str(target.parent),
             "ER_ICON": icon}
    try:
        done = subprocess.run(["powershell", "-NoProfile", "-Command", SHORTCUT_SCRIPT],
                              env={**os.environ, **names}, creationflags=subprocess.CREATE_NO_WINDOW,
                              capture_output=True, timeout=30).returncode == 0
    except subprocess.TimeoutExpired:
        done = False
    if not done:
        link.unlink(missing_ok=True)  # it starts as an empty file
        raise OSError("Windows didn't make the shortcut")
    return True


def update_shortcuts(today: date | None = None) -> subprocess.Popen | None:
    """Santa hat on or off for the shortcuts on the desktop. Doesn't wait for it. None = nothing to do.
    A shortcut with an icon you picked yourself is left alone."""
    wanted = icon_for(today or date.today())
    try:
        links = []
        for kind in ("both", "counter"):
            link = shortcut_path(kind)
            data = link.read_bytes() if link.exists() else b""
            if any(str(icon).encode("utf-16-le") in data for icon in OUR_ICONS if icon != wanted):
                links.append(str(link))
        if not links:
            return None
        return subprocess.Popen(["powershell", "-NoProfile", "-Command", ICON_SCRIPT],
                                env={**os.environ, "ER_LINKS": "|".join(links), "ER_ICON": str(wanted)},
                                creationflags=subprocess.CREATE_NO_WINDOW)
    except OSError:
        return None  # only a picture, not worth a message


def start_counter() -> None:
    subprocess.Popen([sys.executable, "-m", "er_counter"], cwd=ROOT)  # does nothing if it's already open


def start_game(launcher: str) -> None:
    os.startfile(launcher, cwd=str(Path(launcher).parent))


def _try(root: tk.Tk, what: str, action, *args) -> None:
    try:
        action(*args)
    except OSError as e:
        messagebox.showerror(TITLE, f"{what}:\n{e}", parent=root)


def _offer_shortcut(root: tk.Tk) -> None:
    if not shortcut_path().exists() and messagebox.askyesno(
            TITLE, "Put a shortcut on the desktop that starts the game and the counter?", parent=root):
        make_shortcut()


def _save_choice(root: tk.Tk, launcher: str) -> None:
    if save_launcher(SETTINGS_FILE, launcher):
        messagebox.showinfo(TITLE, "Your settings file was broken, so there's a new one now. "
                            "A copy of the old one is in settings.ini.bak.", parent=root)


def _set_up(root: tk.Tk, old: str) -> str | None:
    """Ask for the launcher and save it. None = cancelled."""
    lost = f"This file is gone, maybe after a mod update:\n{old}\n\n" if old else ""
    messagebox.showinfo(TITLE, lost + HOW_TO_PICK, parent=root)
    launcher = ask_launcher(root, old)
    if launcher is None:
        return None
    _try(root, "Couldn't save your choice, you'll be asked again next time",
         _save_choice, root, launcher)
    if not old:
        _try(root, "Couldn't make the shortcut", _offer_shortcut, root)
    return launcher


def main() -> None:
    root = tk.Tk()
    root.withdraw()
    root.attributes("-topmost", True)  # its questions shouldn't open behind other windows
    set_icon(root)
    try:
        launcher = load_settings(SETTINGS_FILE).launcher
        if not Path(launcher).is_file():
            launcher = _set_up(root, launcher)
        if launcher is None:
            return
        _try(root, "Couldn't start the counter", start_counter)
        if not game_running():
            _try(root, "Couldn't start the game", start_game, launcher)
    finally:
        root.destroy()


if __name__ == "__main__":
    main()

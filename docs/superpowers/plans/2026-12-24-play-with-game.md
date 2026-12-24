# Counter + game in one click Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** `play.bat` starts the counter and the game, asking once which file starts the game.

**Architecture:** `settings.py` reads and writes the launcher path. A new `play.py` does the asking, the shortcut and the starting. The settings window gets a "Game" row that uses the same file window.

**Tech Stack:** Python 3.11, tkinter, pytest. No new packages.

**Spec:** `docs/superpowers/specs/2026-12-24-play-with-game-design.md`

## Global Constraints

- No personal paths in committed files. Simple English in all texts. No Co-Authored-By lines in commits.
- Tests never start the game, open a real file window or touch the real desktop.
- Commit locally per task. Push and tag only after the user has tried it in the game.

## Review Focus

- Path with ` #`, ` ;`, `%`, brackets or accents: saved and read back unchanged (Task 1).
- Path pasted by hand with quotes around it: works (Task 1).
- `settings.ini` locked or broken: a message or a `.bak`, and the launcher isn't lost (Tasks 1, 2).
- Launcher deleted after a mod update: asks again (Task 2).
- Desktop moved to OneDrive: the shortcut lands on the real desktop (Task 2).

---

### Task 0: Commit the icon
- [ ] Run all tests, then commit `extras/`, `README.md`, `er_counter/settings_window.py`, `tests/test_settings_window.py` and these two docs.

### Task 1: The launcher in settings.ini

**Files:** Modify `er_counter/settings.py`, `settings.ini.example`. Test `tests/test_settings.py`.

**Produces:** `Settings.launcher: str = ""`, `save_launcher(path: Path, launcher: str) -> bool` (same meaning and errors as `save_settings`).

- [ ] Failing tests:
  - `save_launcher` then `load_settings(...).launcher` gives the same text for `C:\Games\ERR #2 ;x\100% [é]\2 - Launch (Windows).BAT`
  - `launcher = "C:\a b\x.bat"` reads as `C:\a b\x.bat`; missing or empty reads as `""`
  - saving into a file without `[game]` adds the section and leaves every other line as it was
  - `save_settings` never changes the launcher, also when it replaces a broken file
- [ ] Add to the end of `DEFAULT_TEXT` and the example:
  ```ini

  [game]
  ; the file you start the game or mod with, for play.bat (it asks if this is empty)
  launcher =
  ```
- [ ] Implement. Read the launcher from the raw line, because the parser cuts notes after `;` and `#`. Give `_put` a section argument instead of the fixed `overlay`.
- [ ] `pytest tests/test_settings.py` passes. Commit.

### Task 2: play.py and play.bat

**Files:** Create `er_counter/play.py`, `play.bat` (same as `run.bat`, with `-m er_counter.play`). Modify `.gitignore` (drop `play.bat`). Test `tests/test_play.py`.

**Consumes:** `Settings.launcher`, `save_launcher`, `memory.game_running() -> bool`, `settings_window.set_icon(root)`.

**Produces:**
- `ask_launcher(parent: tk.Tk, current: str = "") -> str | None`: file window (exe, bat, cmd, lnk), None = cancelled; refuses `start_protected_game.exe` and asks again
- `make_shortcut() -> bool`: False if it already exists; `ELDEN RING + Death Counter.lnk`, target `play.bat`, icon `extras/icon.ico`
- `start_counter() -> None`, `start_game(launcher: str) -> None`, `main() -> None`

- [ ] Failing tests, with the windows and starters replaced by fakes:
  - saved launcher exists: counter and game start, nothing is asked
  - no launcher: asks, saves, offers the shortcut, starts both
  - launcher file is gone: asks and saves, doesn't offer the shortcut
  - cancel: nothing saved, nothing started
  - game already running: only the counter starts
  - `start_protected_game.exe`: message, then asks again
  - saving or starting raises `OSError`: message shown, no crash
- [ ] Implement. `start_game` uses `os.startfile(launcher, cwd=<its folder>)`. `make_shortcut` uses PowerShell's `WScript.Shell` with paths passed as environment variables, and gets the desktop from Windows.
- [ ] Tests pass. Make one real shortcut in a temp folder and read it back. Commit.

### Task 3: "Game" row in the settings window

**Files:** Modify `er_counter/settings_window.py`. Test `tests/test_settings_window.py`.

**Consumes:** `ask_launcher`, `save_launcher`, `make_shortcut`. Import `ask_launcher` so that `play.py` and `settings_window.py` don't import each other in a circle (move `set_icon` to `window.py`).

- [ ] Failing tests:
  - the row order ends with `Color`, `Game`; update the existing row tests
  - the row shows `not set`, or the file name cut to 24 characters with `…`
  - left, right or a click on an arrow opens the file window; cancel changes nothing
  - only Save writes it, and only if it was changed in this window
  - the "Add to desktop" button calls `make_shortcut` and says: added, already there, or the error
- [ ] Implement, tests pass, take a screenshot of the window. Commit.

### Task 4: Docs and version
- [ ] `__version__ = "0.7.0"`, `CHANGELOG.md`, README (Run, Settings), Notion page (0.7.0 in the version plan).
- [ ] Run all tests. Commit. The user tries `play.bat` with Reforged, then push and tag `v0.7.0`.

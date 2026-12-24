# 0.6.0 Themes + Settings Window Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A quiet theme, colors, and a small settings window that changes the running counter live.

**Architecture:** `settings.py` reads and saves the file. `themes.py` draws the box and the quiet text;
`ui.Overlay` picks one and handles glow, messages and position. `settings_window.py` edits the values
and shows a real `Overlay` as preview. `app.py` checks the file's modified time and re-applies it.

**Tech Stack:** Python 3.11, tkinter, configparser (no new packages)

**Spec:** `docs/superpowers/specs/2026-12-24-themes-settings-window-design.md`

## Global Constraints

- Defaults: `theme = box`, `quiet_look = two_lines`, `quiet_mode = glow`, `quiet_opacity = 0.35`,
  `color = gold`. The box looks exactly like in 0.5.0 with these.
- `quiet_opacity` limits 0.10-1.0, `opacity` stays 0.2-1.0.
- Colors: gold `#c8b27a`, white `#f2efe6`, red `#c8402f`, blue `#9fc3dc`, or `#rrggbb`.
- Glow: alpha 0.95 for 4000 ms, then fade. Messages stay 5000 ms.
- Loading never raises and never edits an existing file. Only Save writes to it.
- No global hotkeys for the settings window. No personal paths in committed files. No co-author lines.

## Review Focus

- `color = #c8b27a` is a color, not a comment; `opacity = 0.5 # note` still works (Task 1)
- Saving over a file from 0.3.0-0.5.0 keeps comments and other sections, adds missing settings (Task 1)
- Saving over a broken file: old one goes to `settings.ini.bak`, the saved values really load (Task 1)
- Two deaths in a row: the second restarts the glow, no fade in the middle (Task 2)
- Theme changed while F11 or auto-hide has it hidden: it stays hidden (Task 2)

### Task 1: Settings

**Files:** Modify `er_counter/settings.py`, `settings.ini.example`, `tests/test_settings.py`

**Interfaces:** Produces new `Settings` fields `theme, quiet_look, quiet_mode, color: str`,
`quiet_opacity: float`; `THEMES`, `LOOKS`, `MODES: tuple[str, ...]`; `COLORS: dict[str, str]`;
`color_code(color: str) -> str`; `save_settings(path: Path, settings: Settings) -> None`

- [ ] Write failing tests:
  - every new value is read; unknown words give that setting's default and keep the others
  - `quiet_opacity`: `0.05` -> 0.10, `0,30` -> 0.30, `abc` -> 0.35
  - `#C8B27A`, `#c8b27a # note` and `#c8b27a ; note` load as `#c8b27a`; `#12` and `pink` -> `gold`
  - `opacity = 0.5 # note` -> 0.5
  - save then load gives the same `Settings`; only the changed value's line differs, inline notes stay
  - save over `[overlay]\nopacity = 0.4\n\n[bosses]\nauto_boss = no\n`: both kept, new settings
    (with their comment from `DEFAULT_TEXT`) land inside `[overlay]`
  - save over `no section here`: `settings.ini.bak` has the old bytes, load gives the saved values
  - save with a missing file creates it; a BOM file still loads after saving
- [ ] Run `pytest tests/test_settings.py`, expect the new ones to fail
- [ ] Implement. Only `;` stays an inline prefix for configparser; cut `\s+#.*` from values ourselves.
  Save edits line by line, writes a temp file in the same folder, then `os.replace`
- [ ] Run again, all pass. Commit `settings: themes, colors and saving`

### Task 2: Themes and overlay

**Files:** Create `er_counter/themes.py`, `tests/test_themes.py`; modify `er_counter/ui.py`,
`tests/test_window.py`, `tests/test_app.py`

**Interfaces:**
- Consumes Task 1
- Produces `quiet_lines(look: str, boss: str | None, boss_deaths: int, total: int) -> tuple[str, str]`
  (top, bottom; empty = not shown); `Overlay(root: tk.Tk | tk.Toplevel, settings: Settings | None = None,
  preview: bool = False)`; `Overlay.apply(settings)`, `Overlay.glow()`, `Overlay.say(text: str)`,
  `Overlay.render(state, status, message: str | None = None)`

- [ ] Write failing tests:
  - `quiet_lines`: two lines `("Tree Sentinel", "40  ·  Total 112")`, one line
    `("", "Tree Sentinel  ·  40")`, number `("", "40")`; without a boss `("", "Total 112")` for two
    lines and one line, `("", "112")` for number
  - `apply` box -> quiet -> box: right texts, alpha 0.35 then 0.70, no see-through color left on the box
  - `glow`: alpha 0.95 in `glow` and `hidden`, unchanged in `faint` and on the box; ends at 0.35 / 0.0
  - a second `glow` cancels the first timer; `apply` during a glow leaves no old timer running
  - `apply` while hidden by F11 or `set_auto_visible(False)` stays withdrawn
  - quiet `render(..., message="x")` shows it, the same message again doesn't restart it, `None` then
    `"x"` does; it's visible in all three modes and gone after the timeout
- [ ] Run `pytest tests/test_themes.py tests/test_window.py`, expect failures
- [ ] Implement. Move the box drawing to `themes.py` unchanged. Quiet: `-transparentcolor` set to
  `BG`, right-aligned, Cinzel bold 13 / 11 (20 for number). Make the times module constants so tests
  can shorten them. `preview=True`: no dragging, no right-click close, no snapping to the corner
- [ ] Run again, all pass. Commit `overlay: quiet theme and colors`

### Task 3: Wire it into the app

**Files:** Modify `er_counter/app.py`, `tests/test_app.py`

**Interfaces:** Consumes Tasks 1 and 2. Produces `SETTINGS_MS = 1000`

- [ ] Write failing tests with the existing `play` helper:
  - glow on a death, `fight_start` and a saved boss (automatic and F8); not on F10 or a new reading
  - message is `Saved! F8 again = undo` after a kill, `NO_NAME` for a nameless boss, error texts,
    EAC / unsupported statuses; `None` for "reading" and "waiting"
  - F6 says the new run label, since quiet has no status line
  - settings file changed while running: `overlay.apply` gets the new values; unchanged: not called
- [ ] Run `pytest tests/test_app.py`, expect failures
- [ ] Implement. Reload updates look and `only_over_game`; `auto_boss` and `keep` still need a restart
- [ ] Run again, all pass. Commit `apply saved settings while running`

### Task 4: Settings window

**Files:** Create `er_counter/settings_window.py`, `settings.bat`, `tests/test_settings_window.py`

**Interfaces:** Consumes Tasks 1 and 2. Produces `SettingsWindow(root: tk.Tk, path: Path)` with
`settings: Settings`, `move(delta: int)`, `change(delta: int)`, `fake_death()`, `save()`; `main()`

- [ ] Write failing tests:
  - rows are Theme, Look, Behaviour, Strength, Color; `move` and `change` wrap around, Strength
    stops at its limits in steps of 0.05
  - Strength edits `opacity` on box and `quiet_opacity` on quiet
  - Look and Behaviour are greyed out and skipped on box
  - a custom `#rrggbb` stays in the color list while scrolling
  - nothing is written before `save`; `save` writes and shows `Saved!`; a write error shows in the window
- [ ] Run `pytest tests/test_settings_window.py`, expect failures
- [ ] Implement in the box's colors and font: arrows, clicks on ◄ ►, Enter = save, Esc = close.
  Preview = a real `Overlay` on a `Toplevel` with `preview=True`, kept over a backdrop with dark, green
  and bright parts, following the window when it moves. `settings.bat` works like `run.bat` with
  `-m er_counter.settings_window`
- [ ] Run again, all pass. Commit `add the settings window`

### Task 5: Docs, version, real test

**Files:** Modify `README.md`, `CHANGELOG.md`, `er_counter/__init__.py`

- [ ] Version `0.6.0`, changelog entry, README settings table + `settings.bat`
- [ ] Run `pytest`, all pass. Open the window and take a picture of each theme to check it by eye
- [ ] Commit `0.6.0: quiet theme, colors and settings window`
- [ ] User tries it in Elden Ring. Only after their OK: push, tag `v0.6.0`, tick the two Notion tasks

# 0.2.0 Overlay Settings Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A settings file for opacity, and a box that only shows over Elden Ring.

**Architecture:** `settings.py` reads the file once at launch. `window.py` says which app is in front and
decides if the box should show. `app.py` checks 4 times a second and tells the overlay.

**Tech Stack:** Python, tkinter, configparser, ctypes, psutil (no new packages)

**Spec:** `docs/superpowers/specs/2026-12-22-overlay-settings-design.md`

## Global Constraints

- Defaults: `opacity = 0.70`, `only_over_game = yes`. Opacity limits: 0.2-1.0.
- A bad settings file never crashes the app and is never rewritten.
- The game is recognised by process name `eldenring.exe`.

## Review Focus

- `opacity = 0,70` (comma decimals) works as 0.70
- File saved by Notepad with a BOM still loads
- One bad value doesn't reset the other one
- No window in front for a moment (alt-tab animation): keep the box as it was, no flicker
- F11 pressed in another app (browser fullscreen) while the box is auto-hidden: ignored

### Task 1: Settings file

**Files:** Create `er_counter/settings.py`, `settings.ini.example`, `tests/test_settings.py`; modify `.gitignore`

**Interfaces:** Produces `Settings(opacity: float, only_over_game: bool)`, `DEFAULT_TEXT: str`,
`load_settings(path: Path) -> Settings`

- [ ] Write failing tests: file created with `DEFAULT_TEXT`, example file equals `DEFAULT_TEXT`, values read,
  broken file untouched, limits, comma, BOM, one bad value
- [ ] Implement, run `pytest tests/test_settings.py`, commit

### Task 2: Show only over the game

**Files:** Create `er_counter/window.py`, `tests/test_window.py`; modify `er_counter/memory.py`,
`er_counter/ui.py`, `er_counter/app.py`

**Interfaces:**
- Consumes `load_settings`
- Produces `foreground_app() -> "game" | "self" | "other" | None`,
  `should_show(only_over_game: bool, game_running: bool, front: str | None, current: bool) -> bool`,
  `game_running() -> bool` in `memory.py`, `Overlay(root, opacity=0.70)`, `Overlay.set_auto_visible(bool)`

- [ ] Write failing tests for every `should_show` case, and for F11 + auto hide in `Overlay`
- [ ] Implement, run all tests, commit
- [ ] Check on real windows: box hides and returns without taking focus

### Task 3: Release

- [ ] `__version__ = "0.2.0"`, changelog entry, README settings section, commit
- [ ] Tag `v0.2.0` after the user has tried it in the game

# 0.2.0: Overlay settings - Design

## Why
The box is almost solid (88%) and stays on top of every app, not just Elden Ring.

## Goals
- `settings.ini` next to `state.json`, created with defaults and short comments on first launch:

  ```ini
  [overlay]
  ; 0.2 = almost invisible, 1.0 = solid
  opacity = 0.70
  only_over_game = yes
  ```

- Read once at launch. Restart the counter to apply changes.
- Missing or broken value: use the default, never crash. The user's file is not rewritten.
- Opacity outside 0.2-1.0 is moved to the nearest limit.
- With `only_over_game = yes`:
  - Game not running: box is visible, shows "Waiting for Elden Ring..."
  - Game running: box is visible only while the game is the active window
  - The counter's own windows (F7 search, new character popup, dragging the box) count as the game,
    so the box doesn't vanish while they are used
- With `only_over_game = no`: always on top, like 0.1.0.
- F11 wins: hidden with F11 stays hidden until F11 is pressed again.
- Deaths and hotkeys keep working while the box is hidden.

## Non-goals
- No settings window, no live reload.
- Nothing from 0.3.0 (history folders, totals) or 0.4.0 (F7 boss detection).

## Approaches
1. Keep the tkinter window, check the active window a few times per second (picked): small change,
   works in borderless like today.
2. Draw inside the game (Rust + hudhook): truly part of the game, but a full rewrite. Kept as a
   separate learning project.

Settings format: `.ini` over `.py` (a typo would break the program) and `.cfg` (same thing, less
familiar name). Python reads `.ini` without extra packages.

## Builder's calls
- `settings.ini` is gitignored, since it is personal. `settings.ini.example` with the defaults is committed.
- The game is recognised by its process name (`eldenring.exe`), not the window title.
- When done: version 0.2.0, changelog entry, README section about settings.

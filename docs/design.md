# ER Death Counter — Design (2026-12-19)

## Why
User plays Elden Ring Reforged offline (Seamless Co-op, EAC off) with a friend, borderless windowed.
Wants a simple counter: per-boss deaths with boss names, plus session and total deaths. Existing tools
were too big (Tarnished's Chronicle) or need building in C++ (erri120's mod).

## Goals
- Small always-on-top window (corner of screen), shows:
  `<Boss name>` / `Boss: N   Session: N   Total: N`
- Automatic death detection by reading the death count from game memory (pymem), polled a few times/sec.
- Boss search: hotkey opens a search box, typing filters the full base game + Shadow of the Erdtree boss
  list; free-text names allowed (Reforged's extra bosses).
- BOSS DEAD hotkey: appends `{boss_name}: {deaths}` to a history file, clears the current boss.
- Counters persist between runs (JSON). Session counter resets each launch.
- Hotkeys (global, work while game focused): F7 search, F8 boss dead, F9 +1, F10 -1, F11 hide/show.

## Safety
- If EasyAntiCheat is detected running, never open/read game memory; show a notice, manual F9/F10 only.
- If memory reading fails (game update, game not running), fall back to manual counting and keep retrying.

## Non-goals
- No screen reading / OCR. No stats/charts. No friend's deaths (counts only this PC). No ReShade/in-game
  rendering (possible later Rust rewrite with hudhook as a learning project).

## Approaches considered
1. Python overlay window (picked): easy to build/tweak, works in borderless.
2. ReShade addon: in-game, any display mode, but C++ and much harder.
3. Fork erri120's DLL mod: C++, boss search painful.
Picked 1 for speed and simplicity; Rust/hudhook rewrite later as a "lock in" project.

## Builder's calls
- Python + tkinter (stdlib) for UI, `pymem` for memory, `keyboard` for global hotkeys.
- Death count found via AOB/pointer scan like DSDeaths / ERTools (GameDataMan -> death count).
- Folder: C:\Users\bjovm\claudy\er-death-counter; data files next to the script.

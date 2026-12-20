# ER Death Counter

Small always-on-top box that counts Elden Ring deaths: per boss, this session, and total.
Deaths are read automatically from the game (offline / EasyAntiCheat off only).

## Run

Double-click `run.bat`. Drag the box with the mouse to move it.

First time on a new PC:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Hotkeys

| Key | Does |
|-----|------|
| F7  | Search / pick a boss (type, arrows, Enter; Esc cancels). No match = your typed name is used. F7 + Enter right away = No boss (exploring) |
| F8  | BOSS DEAD: writes `Boss name: deaths` to `history\<character>.txt` (later kills: `Boss name (NG+1): deaths`) |
| F9  | +1 death (manual) |
| F10 | -1 death (fix a mistake) |
| F11 | Hide / show the box |

To close it: right-click the box.

## Notes

- If EasyAntiCheat is running, the game memory is never touched; F9/F10 still work.
- If hotkeys do nothing while the game is focused, run `run.bat` as administrator.
- Every character (read from the game) has its own counts and history. A new character name asks once: new character, or renamed from an old one?
- Session resets every launch; total and every boss's count are saved in `state.json`.
- Switching bosses with F7 keeps each boss's count, so you can come back later. F8 resets that boss.
- Names you type that aren't in the list (mod bosses) are remembered and show up in search.
- The game reports 0 deaths on loading screens, so on a brand new character the very first death
  isn't auto-counted. Press F9 once.

## Credits

Font: [Cinzel](https://github.com/NDISCOVER/Cinzel) by The Cinzel Project Authors, SIL Open Font License 1.1 (`er_counter/fonts/OFL.txt`).

<img src="extras/derpy.png" width="128" alt="Goofy skull with its tongue out and tally marks on its forehead">

# ER Death Counter

Small box (or just text) on top of the game that counts Elden Ring deaths: per boss, this session, and total.
Deaths, bosses and kills are read automatically from the game (offline / EasyAntiCheat off only).

## Run

| File | Does |
|------|------|
| `run_counter.bat` | Starts only the counter |
| `run_game_and_counter.bat` | Starts the counter and the game |
| `settings.bat` | Opens the settings |

Drag the box with the mouse to move it.

The first time, `run_game_and_counter.bat` asks which file you start the game with. With a mod, pick the mod's own launcher, the offline one.
It can also put a shortcut on your desktop. Deleted it? "Add to desktop" in `settings.bat` makes a new one: game + counter, only the counter, or only the game.

First time on a new PC:

```
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
```

## Bosses

You don't have to press anything:

- The fight starts: the boss is picked, with the name from his health bar.
- You die in the fight: +1 for the boss. Deaths outside the fight are "Other deaths".
- You leave: he keeps his count.
- You win: the kill is saved. F8 = undo.
- Co-op: if your friend wins while you're down, that try was a win, so your death goes to "Other deaths".

If a kill isn't saved, press F8. Two-phase bosses work too. Several bosses at once are one fight, named like `Demi-Human Chief x2`. When they're different, the counter shows `Crucible Knight & others` and the history has all the names on the health bars (3 at most).

## Hotkeys

| Key | Does |
|-----|------|
| F6  | Next playthrough: NG, NG+1, ... and back to NG. Only needed if the counter got it wrong (ignored while the box is auto-hidden) |
| F7  | Search / pick a boss yourself. A boss picked outside a fight gets every death until the next fight starts (type, arrows, Enter; Esc cancels). No match = your typed name is used. F7 + Enter right away = No boss (exploring) |
| F8  | BOSS DEAD, for when the counter missed it: writes `Boss name: deaths` to the history. F8 again = undo, until you pick another boss |
| F9  | +1 death (manual) |
| F10 | -1 death (fix a mistake) |
| F11 | Hide / show the box (only while the box could be showing) |

To close it: right-click the box (or the letters in the quiet theme).

## Settings

Double-click `settings.bat`: arrows to scroll through the looks, Enter to save. The counter changes right away. The preview sits on real screenshots, click the picture for the next one.

You can also edit `settings.ini` by hand. It's created on first launch (defaults are in `settings.ini.example`). Restart the counter after changing `auto_boss` or `keep`, the rest works right away. If your file is older, saving once in `settings.bat` adds the missing look settings.

| Setting | Does |
|---------|------|
| `theme` | `box` = the classic look, `quiet` = just text over the game |
| `color` | `gold`, `white`, `red`, `blue`, or a color code like `#c8b27a` |
| `corner` | Where it sits: `top_right`, `top_left`, `bottom_right` or `bottom_left`. Dragging still works, until you restart or pick another corner |
| `language` | `english`, or `elden_rong` (see below) |
| `opacity` | Box only: 0.2 = almost invisible, 1.0 = solid |
| `quiet_look` | Quiet only: `number`, `one_line` or `two_lines` |
| `quiet_mode` | Quiet only: `faint`, `glow` = faint but lights up when something happens, `hidden` = only shows then |
| `quiet_opacity` | Quiet only: 0.1 = almost invisible, 1.0 = solid |
| `only_over_game` | `yes` = the box only shows while you're in Elden Ring, `no` = always on top |
| `auto_boss` | `yes` = bosses are picked and saved by themselves, `no` = only with F7 and F8 |
| `keep` | How many backups to keep, 0 = no backups |
| `close_with_game` | `yes` = the counter closes by itself after the game does, `no` = it stays open |
| `close_time` | How many seconds it waits before closing, 30 if you don't change it. 0 = right away (it can take up to 5 seconds to notice that the game is gone) |
| `launcher` | The file you start the game with, for `run_game_and_counter.bat`. Empty = it asks |

## Elden Rong

The "Language" row in `settings.bat` has a second language: Elden Rong. It started as a typo. It only changes the words you see, everything works the same. Errors stay in normal English.

| Elden Rong | Means |
|------------|-------|
| Roundtable Fold | The settings window |
| Great Rune: The Golden Border / Maidenless Mode | Theme: box / quiet |
| Drip: only the pain / straight sword / twinblade | Look: number / one line / two lines |
| Poise: always hollow / hollow + grace / hidden, ambush ahead | Behaviour: always faint / faint + glow / hidden until you die |
| Vigor | Strength: how see-through it is |
| Dye | Color |
| Grace Site | Corner |
| Tongue | Language, to go back to English |
| Fog Gate | Game: the file `run_game_and_counter.bat` starts |
| Foul Tarnished | "Fake death" button |
| Rest at Grace | "Save" button |
| Summon to desktop | "Add to desktop" button: the suffering = the game, the shame = the counter |
| Foe, Shame, Total shame | Deaths to this boss, this session, in total |
| Deaths to great enemies | Boss deaths |
| Gravity, the Undefeated | Other deaths |
| YOU DIED | Total deaths |

## History

Each character has a folder in `history`:

| File | What's in it |
|------|--------------|
| `game.txt` | Bosses beaten in your first playthrough, with totals at the bottom |
| `ng1.txt`, `ng2.txt`, ... | Same for NG+1, NG+2, ... Created after the first boss kill there |
| `totals.txt` | Deaths per playthrough and all together |

- "Boss deaths" includes bosses you haven't beaten yet.
- The same boss beaten twice in one playthrough shows up as `Boss name (2)`.
- Two different bosses with the same name each have their own count, and the history says where they were: `Tree Sentinel (Bridge of Sacrifice): 55`.
- The files are written from `state.json`, so changes you make in them get overwritten.
- The playthrough follows the game's NG+ number. This isn't tested in a real NG+ yet.

## Backups

Every start copies `state.json` and `history` to `backups\<date>`, if something changed since the last backup.

To go back to one:

1. Close the counter (right-click the box).
2. Delete `state.json` and the `history` folder.
3. Copy both from the backup into the counter's folder.

## Notes

- If EasyAntiCheat is running, the game memory is never touched; F9/F10 still work.
- If hotkeys do nothing while the game is focused, run `run_counter.bat` as administrator.
- Every character (read from the game) has its own counts and history. A new character name asks once: new character, or renamed from an old one?
- Session resets every launch; everything else is saved in `state.json`.
- Switching bosses with F7 keeps each boss's count, so you can come back later.
- Names you type that aren't in the list (mod bosses) are remembered and show up in search.
- The game reports 0 deaths on loading screens, so on a brand new character the very first death
  isn't auto-counted. Press F9 once.

## License

The code is under the [MIT license](LICENSE). The font has its own license (see Credits), and the Elden Ring screenshots show the game, which belongs to its owners.

## Credits

Font: [Cinzel](https://github.com/NDISCOVER/Cinzel) by The Cinzel Project Authors, SIL Open Font License 1.1 (`er_counter/fonts/OFL.txt`).

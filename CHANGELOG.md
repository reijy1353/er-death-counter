# Changelog

New feature = middle number goes up (0.2.0). Bug fix = last number goes up (0.2.1).
Everything before 1.0.0 is early access.

## 0.9.1 - 2026-12-27

- Clearer names: `run.bat` is `run_counter.bat` now, and `play.bat` is `run_game_and_counter.bat`
- Desktop shortcuts don't need those files anymore. Old ones change by themselves the first time you start the counter with a new file

## 0.9.0 - 2026-12-27

- Two bosses with the same name in different places don't share deaths anymore
- The history says where they were: `Tree Sentinel (Limgrave): 15`, `Tree Sentinel (Bridge of Sacrifice): 55`
- `close_time` in `settings.ini`: how many seconds the counter waits before it closes after the game, 0 = right away

## 0.8.1 - 2026-12-27

- Several bosses at once get their own name: `Demi-Human Chief x2`, or `Crucible Knight & others` when they're different. The history has all the names: `Crucible Knight, Misbegotten Warrior: 3`
- The counter closes by itself about 30 seconds after the game. `close_with_game = no` in `settings.ini` keeps it open
- Fixed: the look could go back to the default when `settings.ini` was in use for a moment
- Fixed: a message on the box got lost when you switched to the quiet theme

## 0.8.0 - 2026-12-25

- Choose which corner the counter sits in: "Corner" in `settings.bat`, or `corner` in `settings.ini`
- New language: Elden Rong, for people who want way too much Elden Ring in their death counter. "Language" in `settings.bat`, English stays the default
- The preview in `settings.bat` shows the counter in its corner, on real Elden Ring screenshots. Click the picture for the next one
- The F7 search opens above the counter when there's no room below it

## 0.7.3 - 2026-12-24

- "Add to desktop" in `settings.bat` lets you choose: game + counter, only the counter, or only the game
- Desktop shortcuts wear the Santa hat too. They change by themselves when you start the counter or open the settings

## 0.7.2 - 2026-12-24

- Fixed: the desktop shortcut could still show the first icon. If yours does, or has no icon, delete it and use "Add to desktop" in `settings.bat`

## 0.7.1 - 2026-12-24

- New icon: a goofy 3D skull. It wears a Santa hat in the counter's windows from December 1 to January 6
- The first icon lives in `extras/the-forgotten-inbetween`, the flat drawings in `extras/2dimensional-lands`

## 0.7.0 - 2026-12-24

- `play.bat` starts the counter and the game together. The first time it asks what you start the game with (your mod's launcher)
- If the launcher is gone, for example after a mod update, it asks again
- Desktop shortcut: offered the first time, or with "Add to desktop" in `settings.bat`
- `settings.bat` has a "Game" row to change the launcher
- The counter has an icon
- If you made your own `play.bat`, updating with git replaces it

## 0.6.0 - 2026-12-24

- Quiet theme: only text over the game, faint, and it lights up when you die, a fight starts or a boss is saved
- `settings.bat` opens a small window: scroll through the looks with a live preview and save
- Colors: gold, white, red, blue, or any color code
- Changes to `[overlay]` in `settings.ini` work right away, no restart
- The box is still the default

## 0.5.0 - 2026-12-22

- Every start makes a backup of your counts and history in the `backups` folder, if something changed
- Keeps the newest 10, change it with `keep` in `settings.ini` (0 = no backups)

## 0.4.0 - 2026-12-22

- Bosses are picked by themselves when their health bar shows up, with the name from the game (mod bosses too)
- Kills are saved by themselves, F8 = undo
- Deaths outside the fight count as "Other", even if the last boss is still on the box
- Bosses that change name count as one: `First name (Second name): 12`
- F7 in a fight picks the boss from the health bar, F7 again to type a name
- Turn it off with `auto_boss = no` in `settings.ini`
- Not tested yet: two-phase bosses, co-op, several bosses at once. If a kill isn't saved, press F8

## 0.3.0 - 2026-12-22

- Every character has a history folder with one file per playthrough (`game.txt`, `ng1.txt`, ...) and `totals.txt`
- Boss, other and total deaths at the bottom of each file
- Follows your NG+ by itself (not tested in a real NG+ yet), F6 switches by hand
- F8 again right after a kill = undo
- Boss counts start fresh in every playthrough
- Your old history moves into `game.txt` on first launch, the old files stay as a backup
- Fixed: counts made while no character was known were lost on restart

## 0.2.0 - 2026-12-22

- `settings.ini` for your own settings, created on first launch
- The box is more see-through (70% instead of 88%), change it with `opacity`
- The box only shows while you're in Elden Ring, turn that off with `only_over_game = no`

## 0.1.0 - 2026-12-22

First version.

- Counts deaths automatically from the game (offline / EAC off), with F9 / F10 as manual backup
- Deaths per boss, this session and total
- F7 boss search, with your own names for mod bosses, and a "No boss" option
- F8 writes the kill to the character's history file, repeat kills are labeled NG+
- Separate counts and history per character, asks if a new name is new or renamed
- F11 hides / shows the box
- Elden Ring look: Cinzel font, gold border

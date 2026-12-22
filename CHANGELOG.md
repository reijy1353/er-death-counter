# Changelog

New feature = middle number goes up (0.2.0). Bug fix = last number goes up (0.2.1).
Everything before 1.0.0 is early access.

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

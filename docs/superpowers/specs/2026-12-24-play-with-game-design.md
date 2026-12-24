# 0.7.0: Counter + game in one click - Design

## Why
Starting the counter together with the game needs a hand-written `play.bat` with your own path in it.
Other people can't use it, and it breaks when a mod update gets a new folder.

## Goals
- `run.bat` = only the counter, `play.bat` = counter + game, `settings.bat` = settings, now with a "Game" row.
- First `play.bat`: explains what to pick, opens a "choose a file" window, saves the path in `settings.ini`
  (`[game]`, `launcher = ...`), offers a desktop shortcut with the skull icon.
- Settings window: an "Add to desktop" button makes the shortcut again if it got deleted.
- After that it just starts both. If the launcher is gone (mod update), it asks again.
- Works with any launcher: Reforged, Seamless, plain game. `play.bat` has no personal path, so it goes in the repo.
- The skull icon ships with it.

## Non-goals
- Finding the launcher automatically. Installing mods. Changing how the game or EasyAntiCheat starts.
- A bat inside the mod's folder.

## Approaches
1. Pick the launcher once (picked): works for every mod, one click of work.
2. Find the running game and save its path: the running program is the same `eldenring.exe` with or without
   mods, so it would start the game without the mod.
3. A separate setup bat: one more file to explain, and `play.bat` can do it itself.

## Builder's calls
- Cancel in the file window: nothing starts and nothing is saved.
- `start_protected_game.exe` is refused with a message, because it turns EasyAntiCheat on.
  Other online launchers can't be recognized, so the message asks for the offline one.
- Game already open: only the counter starts. Counter already open: only the game starts.
- The shortcut is offered only when no launcher was saved before, and an existing shortcut is never replaced.
- Problems show up in a small window, because there's no console to print to.

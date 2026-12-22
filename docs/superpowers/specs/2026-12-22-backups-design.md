# 0.5.0: Backups - Design

## Why
All counts live in `state.json`. If it breaks or gets deleted, or the counter has a bug, they're gone.

## Goals
- Every start, before anything is read or changed: copy `state.json` and `history/` to
  `backups/2026-12-22--16-30-05/`.
- Nothing changed since the newest backup: no new copy, so restarting a lot doesn't push out old backups.
- Keep the newest 10. `keep` in `settings.ini` under `[backups]` changes that, 0 = no new backups.
- A backup that fails shows a message on the box and never stops the counter.
- Restoring is done by hand: close the counter, copy the files back. Steps are in the README.

## Non-goals
- Backing up the game's own saves (Reforged does that). Cloud backups. A restore button.

## Approaches
1. Dated folders with plain copies (picked): easy to look into and restore, about 10 KB each.
2. Zip files: smaller, but harder to look into, and size doesn't matter here.

## Builder's calls
- Copied to a `.tmp` folder first, then renamed, so a half-finished copy never looks like a backup.
- Only folders with our date format are ever deleted. `keep = 0` deletes nothing.

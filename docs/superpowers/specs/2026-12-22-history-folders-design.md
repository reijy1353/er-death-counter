# 0.3.0: History folders - Design

## Why
One `.txt` per character mixes every playthrough and has no totals. A wrong F8 can't be undone.

## Goals
- `history/<character>/` holds `game.txt`, `ng1.txt`, `ng2.txt`... and `totals.txt`.
- A playthrough file exists only once it has a boss kill.
- Playthrough file: one `Boss: deaths` line per kill, a blank line, then `Boss deaths`, `Other deaths`,
  `Total deaths`. Same boss killed again in one playthrough: `Tree Sentinel (2): 3`.
- `totals.txt`: `game: 16`, `ng1: 5`, a blank line, then the same three totals for everything.
- Bosses not beaten yet count as boss deaths.
- Boss counts start fresh in every playthrough.
- The playthrough follows the game's NG+ number. F6 goes to the next one and wraps around, up to one past
  the last playthrough with a kill. An F6 choice stays until the game's number changes.
- The box shows `gleb · NG` or `gleb · NG+1`.
- F8 with no boss selected right after a kill undoes it: line removed, boss back with its deaths. Works
  until another boss is picked. The box shows `Saved! F8 again = undo`.
- Old `history/<character>.txt` kills and all deaths so far go to `game.txt`. Old files stay as they are,
  and the old `state.json` is copied to `state.json.bak`.

## Non-goals
- F7 boss detection (0.4.0), automatic backups (0.5.0).

## Approaches
1. `state.json` holds everything, the `.txt` files are written from it (picked): totals always add up and
   undo is simple. Hand edits to the `.txt` files get overwritten.
2. The `.txt` files hold the kills: hand edits work, but one typo breaks the totals.

## NG+ number
u32 at `[[GameDataMan]] + 0x120` (`ng_lvl` in fromsoftware-rs, reads 0 on an NG character).
Not tested in a real NG+ yet. Ignored when above 99, when the game reports 0 deaths (loading screen), and
until two readings in a row agree.

## Builder's calls
- F6 is ignored while the box is auto-hidden, like F11: browsers use F6 too.
- A history folder the counter didn't make (`state.json` was deleted) is renamed to `<character> (old)`,
  never overwritten.
- Names that would share a folder on Windows (`Gleb` / `gleb`) get `gleb (2)`.
- Counts made with no character known are saved now too (they were lost on restart before).

# 0.4.0: Automatic bosses - Design

## Why
Picking a boss with F7 and saving the kill with F8 is easy to forget. The game already knows both.

## What the recordings showed (solo, 7 fights, 2 bosses)
| Ending | Boss entity | Fight switch | Flag in the boss's area |
|--------|-------------|--------------|-------------------------|
| Won (2) | goes to 0 | stays on | turns on, up to 1 s after the bar is gone |
| Died (4: boss, fall, NPC) | goes to 0 | goes off, same moment as the death +1 | nothing |
| Left (1) | goes to 0 | goes off | nothing |

The flag is not always the boss's own number: Night's Cavalry is 1043370340, his flag 1043370800.
Both are in the same block of 1000, so the whole block is watched.

## Goals
- Health bar appears: that boss is picked, with the name the game shows.
- Death during the fight: +1 for the boss, whatever killed you. The boss stays on the box.
- Death outside the fight: "Other deaths", even while the last boss is still on the box.
- Left the fight: nothing is saved, the boss keeps its count.
- Won: entity gone while the fight switch is still on, and a flag in its block turned on within 5 s.
  The kill is saved like F8 does, F8 again = undo.
- Only one of the two win signals: not saved, F8 by hand.
- Boss changes name mid-fight: still one boss. The box shows the first name, the history
  `First (Second): 12`.
- Several health bars at once: the first one is the boss.
- F7 during a fight: picks the boss from the health bar. Outside a fight, or pressed again: search, like today.
- Name can't be read: `Couldn't read the name - F7` in red where the boss name goes. Deaths of that fight go to
  the boss you then type.
- A boss picked by hand counts every death, like today, until a fight starts.
- `auto_boss = yes` in `settings.ini`. `no` = exactly like 0.3.0.
- If these spots can't be found (game update), everything works by hand like 0.3.0.

## Non-goals
- Reading the screen. Counting your friend's deaths. Backups (0.5.0).

## Approaches
1. Game memory, two win signals together (picked): exact names, works for Reforged's own bosses.
2. Game memory, public list of "boss beaten" flags: certain, but doesn't know Reforged's own bosses.
3. Reading the screen: slow, and breaks with other languages and resolutions.

## Not tested yet
- Two-phase bosses, co-op (host and guest), several bosses at once. The changelog says so.

## Builder's calls
- Death count, fight and health bar are read in one go, so a death always lands in the right fight.
- The three new objects are found by the class name the game keeps in memory, not by fixed position.
- An existing `settings.ini` is not changed: without the `auto_boss` line it counts as `yes`.
- A kill you already saved with F8 isn't saved a second time.

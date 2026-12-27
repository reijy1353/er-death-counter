# A count for every boss, and where he was (0.9.0)

**Why:** two bosses can share a name (Reforged has a second Tree Sentinel). Dying to one, leaving and
fighting the other mixed their deaths, and the history didn't say which one was where.

**Approach:** the game gives every boss a number (entity id). A boss is saved as `Name#number`.

- Checked in 17 different fights: the same boss always starts with the same number.
- Other ways: the place as the key (depends on where you stand), or only the name (today's problem).
- The place = `FieldArea+0xE4`, text category 19. Checked in the game: Limgrave, Bridge of Sacrifice,
  Coastal Cave. The first place that could be read is kept.
- The history shows the place only when two different bosses in that playthrough share a name.
  Labels that are still the same get `(2)`, like before.
- The overlay, the F7 search and the typed names never show the number.
- Old saves have names without a number. Unbeaten deaths go to the first boss with that name you fight.
- F7 outside a fight: the last unbeaten boss with that name goes on.
- If the place can't be read, everything else still works.

**Not checked yet:** co-op, also in a friend's world.

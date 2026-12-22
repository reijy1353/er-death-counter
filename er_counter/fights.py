"""Turns boss fight readings into events: started, renamed, won, ended."""
from __future__ import annotations

from dataclasses import dataclass

NO_BAR_SECONDS = 2.0  # fight without a health bar for this long = name can't be read
FLAG_BEFORE, FLAG_AFTER = 1.5, 5.0  # the "beaten" flag comes this close to the boss disappearing
NEXT_PHASE_SECONDS = 60.0  # boss gone, no win: may come back as phase two within this time
DEATH_GRACE = 2.0  # the death can be counted a moment after the fight switches off


@dataclass
class Snapshot:
    fight: bool
    entity: int = 0  # the boss's number, 0 = gone
    bars: tuple[int, ...] = ()  # name ids on the health bars
    group: int | None = None  # which block of flags was read (entity // 1000)
    flags: bytes | None = None
    hp: int | None = None  # yours, None = can't tell (loading screen)


def turned_on(old: bytes | None, new: bytes | None) -> bool:
    return bool(old and new) and any(b & ~a for a, b in zip(old, new))


class FightWatcher:
    """Seen in recordings: on a win the boss disappears while the fight switch stays on and a flag in
    the boss's block turns on. When you die or leave, the switch goes off and no flag changes."""

    def __init__(self) -> None:
        self.group: int | None = None  # keep reading this block after the boss is gone
        self._phase = "none"  # none -> fight -> gone (-> fight) -> over
        self._announced = False
        self._nameless = False
        self._seen: set[int] = set()
        self._since = 0.0
        self._ended = self._flag_time = float("-inf")
        self._flags: tuple[int | None, bytes | None] = (None, None)
        self._alive = False
        self.died_to_boss = False  # you're down from a boss fight, until you're back up

    def in_fight(self, now: float) -> bool:
        return self._phase in ("fight", "gone") or now - self._ended <= DEATH_GRACE

    def feed(self, snap: Snapshot | None, now: float) -> list[tuple]:
        """Events: ("start", id or None), ("rename", id), ("won",), ("end",)."""
        # In co-op the game counts your death when you respawn, which can be long after the fight.
        if snap is not None and snap.hp is not None:
            if snap.hp > 0:
                self.died_to_boss = False
            elif self._alive and self._phase in ("fight", "gone"):
                self.died_to_boss = True
            self._alive = snap.hp > 0
        if snap is None or not snap.fight:
            was_fighting = self._phase in ("fight", "gone")
            self._phase, self.group, self._flags = "none", None, (None, None)
            if was_fighting:
                self._ended = now
                return [("end",)]
            return []
        if snap.flags:
            if snap.group == self._flags[0] and turned_on(self._flags[1], snap.flags):
                self._flag_time = now
            self._flags = (snap.group, snap.flags)
        return self._boss_there(snap, now) if snap.entity else self._boss_gone(now)

    def _boss_there(self, snap: Snapshot, now: float) -> list[tuple]:
        self.group = snap.entity // 1000
        if self._phase in ("none", "over"):
            self._announced = self._nameless = False
            self._seen, self._since = set(), now
        self._phase = "fight"
        events: list[tuple] = []
        if snap.bars:
            first = snap.bars[0]
            if not self._announced or self._nameless:
                events.append(("start", first))
                self._announced, self._nameless = True, False
            elif first not in self._seen:  # already seen = the other boss of a duo is left
                events.append(("rename", first))
            self._seen.update(snap.bars)
        elif not self._announced and now - self._since >= NO_BAR_SECONDS:
            events.append(("start", None))
            self._announced = self._nameless = True
        return events

    def _boss_gone(self, now: float) -> list[tuple]:
        if self._phase == "fight":
            self._phase, self._since = ("gone" if self._announced else "none"), now
        if self._phase == "gone":
            gone_for = now - self._since
            if gone_for <= FLAG_AFTER and self._flag_time >= self._since - FLAG_BEFORE:
                self._phase = "over"
                return [("won",)]
            if gone_for > NEXT_PHASE_SECONDS:
                self._phase = "over"
        return []

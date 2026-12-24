"""Reads a boss's health and what multiplies it (difficulty, co-op). Read-only.

Offsets from fromsoftware-rs (WorldChrMan, ChrIns, CSChrDataModule, SpecialEffect).
"""
from __future__ import annotations

import struct
from itertools import combinations
from math import prod

WORLD_NAMES = (".?AVWorldChrManImp@CS@@", ".?AVWorldChrMan@CS@@")
PLAYERS, CHR_SETS = 0x10EE0, 0x1DED8
SEARCH = 0x800  # how far around CHR_SETS to look if a game update moved it
SET_COUNT = 0x10  # then the address of the list, at 0x18
CHR_HANDLE, CHR_EFFECTS, CHR_MODULES = 0x8, 0x178, 0x190
HP = 0x138  # hp, max, max without the cap, base
EFFECT_NEXT, PARAM_HP_RATE = 0x30, 0x10
STABLE_SECONDS = 1.0


class HealthReader:
    """Raises on bad reads, like BossReader. None = this boss can't be found."""

    def __init__(self, pm, slot: int) -> None:
        self._pm, self._slot = pm, slot
        self._sets = CHR_SETS

    def _ptr(self, address: int) -> int:
        return self._pm.read_ulonglong(address)

    def _characters(self, chr_set: int) -> list[int]:
        count, entries = struct.unpack("<I4xQ", self._pm.read_bytes(chr_set + SET_COUNT, 16))
        if not entries or not 0 < count <= 4096:
            return []
        data = self._pm.read_bytes(entries, count * 0x10)
        return [c for i in range(count) if (c := struct.unpack_from("<Q", data, i * 0x10)[0])]

    def _find(self, chr_set: int, handle: int) -> int | None:
        try:
            for character in self._characters(chr_set):
                if self._ptr(character + CHR_HANDLE) == handle:
                    return character
        except Exception:
            pass  # not a list of characters
        return None

    def _boss(self, world: int, handle: int) -> int | None:
        container = handle >> 20 & 0xFF
        chr_set = self._ptr(world + self._sets + container * 8)
        boss = self._find(chr_set, handle) if chr_set else None
        if boss:
            return boss
        start = CHR_SETS - SEARCH
        data = self._pm.read_bytes(world + start + container * 8, 2 * SEARCH)
        for i in range(0, len(data), 8):
            chr_set = struct.unpack_from("<Q", data, i)[0]
            boss = self._find(chr_set, handle) if chr_set > 0xFFFF else None
            if boss:
                self._sets = start + i
                return boss
        return None

    def _effects(self, boss: int) -> list[dict]:
        """Only the ones that change the health."""
        found, seen = [], set()
        entry = self._ptr(self._ptr(boss + CHR_EFFECTS) + 0x8)
        while entry and entry not in seen and len(seen) < 500:
            seen.add(entry)
            param, effect_id = struct.unpack("<Qi", self._pm.read_bytes(entry, 12))
            if param:
                rate = struct.unpack("<f", self._pm.read_bytes(param + PARAM_HP_RATE, 4))[0]
                if abs(rate - 1) > 0.0001:
                    found.append({"id": effect_id, "hp_rate": round(rate, 4)})
            entry = self._ptr(entry + EFFECT_NEXT)
        return found

    def read(self, handle: int) -> dict | None:
        world = self._ptr(self._slot)
        boss = self._boss(world, handle) if world else None
        if not boss:
            return None
        data = self._ptr(self._ptr(boss + CHR_MODULES))
        hp, max_hp, _, base = struct.unpack("<4i", self._pm.read_bytes(data + HP, 16))
        return {"hp": hp, "max_hp": max_hp, "base_hp": base,
                "players": len(self._characters(world + PLAYERS)), "effects": self._effects(boss)}


def counted(health: dict) -> list[dict] | None:
    """The effects that really make up the health. The game also lists some it doesn't use.
    None = no combination fits."""
    effects = health["effects"][:12]
    for size in range(len(effects), -1, -1):
        for some in combinations(range(len(effects)), size):
            total = health["base_hp"] * prod(effects[i]["hp_rate"] for i in some)
            if abs(total - health["max_hp"]) <= 2 + total * 0.0005:  # the game rounds
                return [effects[i] for i in some]
    return None


def summary(name: str, health: dict) -> str:
    def text(effects: list[dict]) -> str:
        return ", ".join(f"{e['id']} x{e['hp_rate']:.2f}" for e in effects) or "none"

    times = f"{health['max_hp'] / health['base_hp']:.2f}" if health["base_hp"] else "?"
    line = (f"{name} | players: {health['players']} | health: {health['max_hp']} = "
            f"{health['base_hp']} x {times} | ")
    used = counted(health)
    if used is None:
        return line + f"effects (don't add up): {text(health['effects'])}"
    ids = {id(e) for e in used}
    unused = [e for e in health["effects"] if id(e) not in ids]
    return line + f"effects: {text(used)}" + (f" | not counted: {text(unused)}" if unused else "")


class HealthLog:
    """Says when a boss's numbers are worth writing down: new, and the same for a second."""

    def __init__(self) -> None:
        self.clear()

    def clear(self) -> None:
        self._now: dict[str, tuple[str, float]] = {}
        self._written: dict[str, str] = {}

    def feed(self, key: str, health: dict, now: float) -> bool:
        text = summary(key, health)  # the health left isn't in there, so hits don't count
        if key not in self._now or self._now[key][0] != text:
            self._now[key] = (text, now)
        if now - self._now[key][1] < STABLE_SECONDS or self._written.get(key) == text:
            return False
        self._written[key] = text
        return True

"""Writes down what the game's memory says during boss fights, to build boss detection (0.4.0).
Bosses' health, and what multiplies it, also goes to recordings/health.txt.

Only reads, and never while EasyAntiCheat runs. Waits for the game, stops when the game closes (or Ctrl+C).
The spots below were found for one game version; the start-up check says if they don't fit.
"""
from __future__ import annotations

import json
import struct
import sys
import time
from datetime import datetime
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent.parent
sys.path[:0] = [str(ROOT), str(HERE)]

import pymem.process  # noqa: E402

from boss_health import WORLD_NAMES, HealthLog, HealthReader, summary  # noqa: E402
from er_counter.memory import GAME_EXE, DeathReader, eac_running, game_running  # noqa: E402

FE_MAN, MSG_REPO, FLAG_MAN = 0x3D72910, 0x3D84588, 0x3D6F4D8  # pointers, from eldenring.exe's start
NPC_NAMES = 18  # text category
# From SoulSplitter's boss list: used to check that flags are read correctly
KNOWN_FLAGS = {10000800: "Godrick", 10000850: "Margit", 10010800: "Grafted Scion", 11000800: "Morgott"}


class Game:
    def __init__(self, reader: DeathReader) -> None:
        self.reader, self.pm = reader, reader._pm
        self.base = pymem.process.module_from_name(self.pm.process_handle, GAME_EXE).lpBaseOfDll
        self.names: dict[int, str] = {}

    def ptr(self, address: int) -> int:
        return self.pm.read_ulonglong(address)

    def name(self, text_id: int) -> str | None:
        if text_id not in self.names:
            self.names[text_id] = self._find_name(text_id)
        return self.names[text_id]

    def _find_name(self, text_id: int) -> str | None:
        fmg = self.ptr(self.ptr(self.ptr(self.ptr(self.base + MSG_REPO) + 8)) + 8 * NPC_NAMES)
        groups = self.pm.read_uint(fmg + 0xC)
        table = self.ptr(fmg + 0x18)
        table = table if table > 1 << 32 else fmg + table
        for i in range(groups):
            index, first, last = struct.unpack("<iii", self.pm.read_bytes(fmg + 0x28 + i * 16, 12))
            if first <= text_id <= last:
                text = self.ptr(table + 8 * (index + text_id - first))
                if not text:
                    return None
                text = text if text > 1 << 32 else fmg + text
                raw = b""
                while len(raw) < 200 and (c := self.pm.read_bytes(text + len(raw), 2)) != b"\0\0":
                    raw += c
                return raw.decode("utf-16-le", "replace")
        return None

    def flag_block(self, group: int) -> bytes | None:
        """The bits of flags group*1000 .. group*1000+999 (same tree walk the game does)."""
        man = self.ptr(self.base + FLAG_MAN)
        if not man:
            return None  # the game is still starting
        size, start = self.pm.read_uint(man + 0x20), self.ptr(man + 0x28)
        head = found = self.ptr(man + 0x38)
        node = self.ptr(head + 8)
        for _ in range(64):
            if self.pm.read_bytes(node + 0x19, 1) != b"\0":
                break
            if self.pm.read_uint(node + 0x20) < group:
                node = self.ptr(node + 0x10)
            else:
                found, node = node, self.ptr(node)
        if found == head or self.pm.read_uint(found + 0x20) != group:
            return None
        kind = self.pm.read_uint(found + 0x28)
        if kind == 1:
            address = start + size * self.pm.read_uint(found + 0x30)
        elif kind == 2:
            return None
        else:
            address = self.ptr(found + 0x30)
        return self.pm.read_bytes(address, 125) if address else None

    def flag(self, flag_id: int) -> bool | None:
        block = self.flag_block(flag_id // 1000)
        n = flag_id % 1000
        return bool(block[n >> 3] >> (7 - (n & 7)) & 1) if block else None

    def snapshot(self) -> dict:
        man = self.ptr(self.reader._slot)
        if not man:
            return {"loaded": False}
        d = self.pm.read_bytes(man, 0x140)
        u32 = lambda o: struct.unpack_from("<I", d, o)[0]  # noqa: E731
        fe = self.ptr(self.base + FE_MAN)
        bars, message, hp = [], None, None
        if fe:
            for i in range(3):
                text_id, handle, damage = struct.unpack(
                    "<i4xQi", self.pm.read_bytes(fe + 0x5BF0 + i * 0x20, 20))
                if text_id != -1:
                    bars.append({"slot": i, "id": text_id, "name": self.name(text_id),
                                 "handle": hex(handle), "damage": damage})
            message = self.pm.read_int(fe + 0x80 + 0x36E0)
            hp = self.pm.read_uint(fe + 0x80 + 0x4)
        return {"loaded": True, "character": self.reader.read_name(), "deaths": u32(0x94),
                "ng": u32(0x120), "fight": d[0xC0], "helpers": u32(0xC4), "entity": u32(0xC8),
                "npc_param": u32(0xCC), "death_state": struct.unpack_from("<i", d, 0xD4)[0],
                "just_died": d[0xD9], "bars": bars, "message": message, "hp": hp}


def without_noise(snap: dict) -> dict:
    """What counts as a change: not every hit, only whether you're alive."""
    snap = dict(snap)
    snap["hp"] = bool(snap.get("hp"))
    snap["bars"] = [{k: v for k, v in b.items() if k != "damage"} for b in snap.get("bars", [])]
    return snap


def flipped(old: bytes, new: bytes, group: int) -> list[str]:
    out = []
    for i, (a, b) in enumerate(zip(old, new)):
        for bit in range(8):
            if (a ^ b) >> (7 - bit) & 1:
                out.append(f"{group * 1000 + i * 8 + bit}={'on' if b >> (7 - bit) & 1 else 'off'}")
    return out


def health_reader(reader: DeathReader) -> HealthReader:
    """Finds the list of characters by its class name, like the counter finds its objects."""
    bosses = reader.boss_reader()
    bosses.locate()
    for slot in bosses._candidates or ():
        if bosses._class_name(slot) in WORLD_NAMES:
            return HealthReader(reader._pm, slot)
    raise LookupError("can't find the list of characters")


class HealthWatch:
    """Boss health for health.txt. Its problems never stop the rest of the recording."""
    EVERY, WAIT_AFTER_ERROR = 0.5, 5.0

    def __init__(self, connect, path: Path, log) -> None:
        self.connect, self.path, self.log = connect, path, log
        self.reader, self.notes, self.next, self.said = None, HealthLog(), 0.0, None

    def tick(self, bars: list[dict], now: float) -> None:
        if not bars:
            self.notes.clear()
            return
        if now < self.next:
            return
        self.next = now + self.EVERY
        try:
            self.reader = self.reader or self.connect()
            for bar in bars:
                name = bar["name"] or str(bar["id"])
                health = self.reader.read(int(bar["handle"], 16))
                if health is None:
                    raise LookupError(f"can't find {name}")
                if self.notes.feed(name, health, now):
                    self.log("health", health)
                    with self.path.open("a", encoding="utf-8") as f:
                        f.write(f"{datetime.now():%Y-%m-%d %H:%M} | {summary(name, health)}\n")
        except Exception as e:
            self.next = now + self.WAIT_AFTER_ERROR
            if self.said != str(e):
                self.said = str(e)
                self.log("health error", str(e))


def record(game: Game, log) -> None:
    health = HealthWatch(lambda: health_reader(game.reader), ROOT / "recordings" / "health.txt", log)
    last, last_error, blocks, next_alive, checked = None, None, {}, 0.0, False
    while True:
        now = time.monotonic()
        if now >= next_alive:
            next_alive = now + 5
            if eac_running() or not game_running():
                log("game closed", {})
                return
        try:
            snap = game.snapshot()
            if snap.get("character") and not checked:  # before that there are no flags to check
                log("flag check", {n: game.flag(f) for f, n in KNOWN_FLAGS.items()})
                checked = True
            health.tick(snap.get("bars", []), now)
            if without_noise(snap) != last:
                last = without_noise(snap)
                log("change", snap)
            entity = snap.get("entity")
            if entity:
                blocks.setdefault(entity // 1000, None)  # keep watching after the fight ends
            for group, old in blocks.items():
                new = game.flag_block(group)
                if old and new and old != new:
                    log("flags", flipped(old, new, group))
                blocks[group] = new or old
        except Exception as e:  # loading screens move things around
            if last_error != type(e):
                last_error = type(e)
                log("read error", str(e))
        time.sleep(0.1)


def main() -> None:
    folder = ROOT / "recordings"
    folder.mkdir(exist_ok=True)
    path = folder / f"{datetime.now():%Y-%m-%d_%H-%M-%S}.txt"
    print("Waiting for Elden Ring...", flush=True)
    reader = DeathReader()
    while eac_running() or not reader.try_attach():
        time.sleep(3)
    with path.open("w", encoding="utf-8") as f:
        def log(kind: str, data: object) -> None:
            line = f"{datetime.now():%H:%M:%S.%f}"[:-3] + f" {kind}: {json.dumps(data, ensure_ascii=False)}"
            f.write(line + "\n")
            f.flush()
            print(line, flush=True)

        print("Recording. Just play, this stops when the game closes.", flush=True)
        record(Game(reader), log)
    print("Saved", path)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass

"""Reads the current boss fight from the game: who it is, and the flags around it. Read-only.

Offsets from fromsoftware-rs and SoulSplitter, checked against recordings of real fights.
"""
from __future__ import annotations

import re
import struct

from .fights import Snapshot

# mov r64, [rip+disp32]; test r64, r64  = how the game loads its global objects
GLOBAL_LOAD = re.compile(rb"\x48\x8b[\x05\x0d\x15\x1d\x25\x2d\x35\x3d](.{4})\x48\x85", re.DOTALL)
FE_MAN, MSG_REPO, FLAG_MAN = "CSFeManImp", "MsgRepositoryImp", "CSFD4VirtualMemoryFlag"
CHUNK, OVERLAP = 16 * 1024 * 1024, 64

GDM_FIGHT, GDM_ENTITY = 0xC0, 0xC8
HP_OFFSET = 0x84
BARS_OFFSET, BAR_SIZE, BAR_COUNT = 0x5BF0, 0x20, 3
NPC_NAMES = 18  # text category
FLAGS_PER_GROUP = 1000
MAX_NAME_BYTES = 200


class BossReader:
    """One per game process. Raises on bad reads; the caller treats that as "don't know"."""

    def __init__(self, pm, base: int, size: int) -> None:
        self._pm, self._base, self._size = pm, base, size
        self._candidates: set[int] | None = None
        self._slots: dict[str, int] = {}
        self._names: dict[int, str | None] = {}

    @property
    def ready(self) -> bool:
        return len(self._slots) == 3

    def locate(self) -> bool:
        """Find the three objects by class name. They may not exist yet at the title screen: retry."""
        if self.ready:
            return True
        if self._candidates is None:
            self._candidates = self._scan()
        for slot in self._candidates:
            name = self._class_name(slot)
            for wanted in (FE_MAN, MSG_REPO, FLAG_MAN):
                if name == f".?AV{wanted}@CS@@":
                    self._slots.setdefault(wanted, slot)
        return self.ready

    def _scan(self) -> set[int]:
        found = set()
        for pos in range(0, self._size, CHUNK):
            try:
                data = self._pm.read_bytes(self._base + pos, min(CHUNK + OVERLAP, self._size - pos))
            except Exception:
                continue
            for m in GLOBAL_LOAD.finditer(data):
                slot = pos + m.start() + 7 + struct.unpack("<i", m[1])[0]
                if 0 < slot < self._size:
                    found.add(self._base + slot)
        return found

    def _class_name(self, slot: int) -> str | None:
        """Class name of the object a global points to, from the compiler's type info."""
        in_module = range(self._base, self._base + self._size)
        try:
            vtable = self._ptr(self._ptr(slot))
            if vtable not in in_module:
                return None
            locator = self._ptr(vtable - 8)
            if locator not in in_module:
                return None
            descriptor = self._base + self._pm.read_uint(locator + 0xC)
            return self._pm.read_bytes(descriptor + 0x10, 64).split(b"\0")[0].decode("ascii")
        except Exception:
            return None

    def _ptr(self, address: int) -> int:
        return self._pm.read_ulonglong(address)

    def snapshot(self, gdm: int, group: int | None) -> Snapshot:
        """group = block of flags to keep reading once the boss is gone."""
        data = self._pm.read_bytes(gdm + GDM_FIGHT, GDM_ENTITY + 4 - GDM_FIGHT)
        fight = data[0] == 1
        entity = struct.unpack_from("<I", data, GDM_ENTITY - GDM_FIGHT)[0]
        fe = self._ptr(self._slots[FE_MAN])  # 0 on loading screens
        hp = self._pm.read_uint(fe + HP_OFFSET) if fe else None
        if not fight:
            return Snapshot(False, hp=hp)
        group = entity // FLAGS_PER_GROUP if entity else group
        flags = self._flag_block(group) if group is not None else None
        return Snapshot(True, entity, self._bars(fe) if fe else (), group, flags, hp)

    def _bars(self, fe: int) -> tuple[int, ...]:
        data = self._pm.read_bytes(fe + BARS_OFFSET, BAR_SIZE * BAR_COUNT)
        ids = [struct.unpack_from("<i", data, i * BAR_SIZE)[0] for i in range(BAR_COUNT)]
        return tuple(i for i in ids if i > 0)

    def _flag_block(self, group: int) -> bytes | None:
        """The bits of flags group*1000 to group*1000+999 (same tree search the game does)."""
        man = self._ptr(self._slots[FLAG_MAN])
        if not man or self._pm.read_uint(man + 0x1C) != FLAGS_PER_GROUP:
            return None
        head = found = self._ptr(man + 0x38)
        node = self._ptr(head + 0x8)
        for _ in range(64):
            if self._pm.read_bytes(node + 0x19, 1) != b"\0":
                break
            if self._pm.read_uint(node + 0x20) < group:
                node = self._ptr(node + 0x10)
            else:
                found, node = node, self._ptr(node)
        if found == head or self._pm.read_uint(found + 0x20) != group:
            return None
        kind = self._pm.read_uint(found + 0x28)
        if kind == 1:
            address = (self._ptr(man + 0x28)
                       + self._pm.read_uint(man + 0x20) * self._pm.read_uint(found + 0x30))
        elif kind == 2:
            return None
        else:
            address = self._ptr(found + 0x30)
        return self._pm.read_bytes(address, FLAGS_PER_GROUP // 8) if address else None

    def name(self, text_id: int) -> str | None:
        """The name the game shows for this id, or None if it can't be read."""
        if text_id not in self._names:
            try:
                name = self._find_name(text_id)
            except Exception:
                return None  # maybe only a bad moment: try again next time
            self._names[text_id] = name
        return self._names[text_id]

    def _find_name(self, text_id: int) -> str | None:
        repo = self._ptr(self._slots[MSG_REPO])
        texts = self._ptr(self._ptr(self._ptr(repo + 0x8)) + 8 * NPC_NAMES)
        groups = self._pm.read_uint(texts + 0xC)
        table = self._in_file(texts, self._ptr(texts + 0x18))
        data = self._pm.read_bytes(texts + 0x28, min(groups, 20_000) * 16)
        for i in range(0, len(data), 16):
            index, first, last = struct.unpack_from("<iii", data, i)
            if first <= text_id <= last:
                offset = self._ptr(table + 8 * (index + text_id - first))
                return self._text(self._in_file(texts, offset)) if offset else None
        return None

    @staticmethod
    def _in_file(start: int, value: int) -> int:
        """Text files hold offsets, which the game may already have turned into addresses."""
        return value if value > 1 << 32 else start + value

    def _text(self, address: int) -> str | None:
        raw = b""
        while len(raw) < MAX_NAME_BYTES:
            char = self._pm.read_bytes(address + len(raw), 2)
            if char == b"\0\0":
                break
            raw += char
        return " ".join(raw.decode("utf-16-le", errors="ignore").split()) or None

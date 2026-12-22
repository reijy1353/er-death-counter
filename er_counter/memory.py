"""Read Elden Ring's death counter from game memory (offline / EAC off only).

Death count = u32 at [[eldenring.exe + GameDataMan] + 0x94] (same chain as DSDeaths / ERTools).
GameDataMan is found with a byte-pattern scan; if that fails, known static offsets are tried.
"""
from __future__ import annotations

import re
import time

import psutil

from .boss_memory import BossReader
from .fights import Snapshot
from .state import MAX_NG

GAME_EXE = "eldenring.exe"
EAC_PROCESSES = {"start_protected_game.exe", "easyanticheat.exe", "easyanticheat_eos.exe"}
DEATHS_OFFSET = 0x94
# mov rax, [rip+disp32]; test rax, rax; je +5; mov rax, [rax+58]; ret; ret
GAMEDATAMAN_AOB = "48 8B 05 ?? ?? ?? ?? 48 85 C0 74 05 48 8B 40 58 C3 C3"
FALLBACK_RVAS = (0x3D5DF38, 0x3D5DF58)  # from ERTools, differ by game patch
MAX_SANE_DEATHS = 100_000
BIG_JUMP = 3  # more than this many deaths at once = switched character/save
UNSUPPORTED_RETRY_SECONDS = 60.0
BOSS_RETRY_SECONDS = 5.0


PLAYER_GAME_DATA_OFFSET = 0x8  # [GameDataMan + 0x8] = PlayerGameData
NG_OFFSET = 0x120  # [GameDataMan + 0x120] = NG+ number (ng_lvl in fromsoftware-rs)
NAME_OFFSET = 0x9C  # character name, UTF-16, up to 16 chars (verified in game)


def decode_name(raw: bytes) -> str | None:
    """UTF-16 name bytes -> text up to the first null; None if empty."""
    name = raw.decode("utf-16-le", errors="ignore").split("\x00")[0].strip()
    return name or None


def eac_running() -> bool:
    for p in psutil.process_iter(["name"]):
        name = (p.info.get("name") or "").lower()
        if name in EAC_PROCESSES:
            return True
    return False


def game_running() -> bool:
    return any((p.info.get("name") or "").lower() == GAME_EXE
               for p in psutil.process_iter(["name"]))


def find_pattern(data: bytes, pattern: str) -> int:
    """Offset of the first match of an IDA-style pattern ("48 8B ?? ..."), or -1."""
    regex = b"".join(
        b"." if tok == "??" else re.escape(bytes([int(tok, 16)])) for tok in pattern.split()
    )
    m = re.search(regex, data, re.DOTALL)
    return m.start() if m else -1


class DeathWatcher:
    """Turns raw death-count readings into "deaths to add"."""

    def __init__(self) -> None:
        self._last: int | None = None

    def feed(self, value: int | None) -> int:
        # The game reports 0 on the title screen / while (re)joining, so 0 = "not loaded".
        if value is None or value == 0:
            self._last = None
            return 0
        last, self._last = self._last, value
        if last is None:
            return 0
        diff = value - last
        return diff if 0 < diff <= BIG_JUMP else 0


class NgWatcher:
    """Turns raw NG+ readings into a number we can trust, or None when there's no news."""

    def __init__(self) -> None:
        self._seen: tuple | None = None
        self._sent: tuple | None = None

    def feed(self, name: str | None, deaths: int | None, ng: int | None) -> int | None:
        # 0 deaths = maybe a loading screen, where the NG+ number would be 0 too.
        reading = (name, ng) if name and deaths and ng is not None else None
        confirmed = reading is not None and reading == self._seen
        self._seen = reading
        if not confirmed or reading == self._sent:
            return None
        self._sent = reading
        return ng


class DeathReader:
    """Attaches to eldenring.exe and reads the death count. Never raises."""

    def __init__(self) -> None:
        self._pm = None
        self._slot: int | None = None  # address holding the GameDataMan pointer
        self._bosses: BossReader | None = None
        self._bosses_retry = 0.0
        self._retry_after = 0.0
        self.unsupported = False  # True when the death counter couldn't be located

    def try_attach(self) -> bool:
        if self._pm is not None and self._slot is not None:
            return True
        now = time.monotonic()
        if now < self._retry_after:
            return False  # backing off after a failed scan: don't rescan ~100 MB every 5 s
        self.detach()
        try:
            import pymem
            import pymem.process

            self._pm = pymem.Pymem(GAME_EXE)  # stored at once so detach() always closes it
            mod = pymem.process.module_from_name(self._pm.process_handle, GAME_EXE)
            slot = self._find_slot(mod.lpBaseOfDll, mod.SizeOfImage)
            if slot is None:
                self.unsupported = True
                self._retry_after = now + UNSUPPORTED_RETRY_SECONDS
                self.detach()
                return False
            self._slot = slot
            self.unsupported = False
            return True
        except Exception:
            self.detach()
            return False

    def _find_slot(self, base: int, size: int) -> int | None:
        chunk, overlap = 16 * 1024 * 1024, 64
        pos = 0
        while pos < size:
            n = min(chunk + overlap, size - pos)
            try:
                data = self._pm.read_bytes(base + pos, n)
            except Exception:
                data = b""
            off = find_pattern(data, GAMEDATAMAN_AOB) if data else -1
            if off >= 0:
                # Pattern found: trust it even if the pointer is still null (title screen).
                disp = int.from_bytes(data[off + 3 : off + 7], "little", signed=True)
                return base + pos + off + 7 + disp
            pos += chunk
        for rva in FALLBACK_RVAS:
            if self._value_at(base + rva) is not None:
                return base + rva
        return None

    def _value_at(self, slot: int) -> int | None:
        try:
            ptr = self._pm.read_ulonglong(slot)
            if not ptr:
                return None
            value = self._pm.read_uint(ptr + DEATHS_OFFSET)
            return value if value <= MAX_SANE_DEATHS else None
        except Exception:
            return None

    def read(self) -> int | None:
        if self._pm is None or self._slot is None:
            return None
        value = self._value_at(self._slot)
        if value is None:
            # Game closed or back at the title screen: if the process is gone, drop it.
            try:
                self._pm.read_ulonglong(self._slot)
            except Exception:
                self.detach()
        return value

    def boss_reader(self) -> BossReader | None:
        """Reader for boss fights in the attached game, or None while it can't be used."""
        if self._pm is None:
            return None
        if self._bosses is None:
            import pymem.process

            mod = pymem.process.module_from_name(self._pm.process_handle, GAME_EXE)
            self._bosses = BossReader(self._pm, mod.lpBaseOfDll, mod.SizeOfImage)
        now = time.monotonic()
        if not self._bosses.ready and now >= self._bosses_retry:
            self._bosses_retry = now + BOSS_RETRY_SECONDS
            self._bosses.locate()
        return self._bosses if self._bosses.ready else None

    def read_fight(self, group: int | None) -> Snapshot | None:
        bosses = self.boss_reader()
        gdm = self._pm.read_ulonglong(self._slot) if bosses else 0
        return bosses.snapshot(gdm, group) if gdm else None

    def read_name(self) -> str | None:
        """Loaded character's name, or None (title screen / not attached)."""
        if self._pm is None or self._slot is None:
            return None
        try:
            gdm = self._pm.read_ulonglong(self._slot)
            pgd = self._pm.read_ulonglong(gdm + PLAYER_GAME_DATA_OFFSET) if gdm else 0
            if not pgd:
                return None
            return decode_name(self._pm.read_bytes(pgd + NAME_OFFSET, 32))
        except Exception:
            return None

    def read_ng(self) -> int | None:
        """NG+ number (0 = first playthrough), or None if it can't be read or looks wrong."""
        if self._pm is None or self._slot is None:
            return None
        try:
            gdm = self._pm.read_ulonglong(self._slot)
            ng = self._pm.read_uint(gdm + NG_OFFSET) if gdm else None
        except Exception:
            return None
        return ng if ng is not None and ng <= MAX_NG else None

    def detach(self) -> None:
        if self._pm is not None:
            try:
                self._pm.close_process()
            except Exception:
                pass
        self._pm = None
        self._slot = None
        self._bosses = None
        self._bosses_retry = 0.0


if __name__ == "__main__":
    if eac_running():
        print("EAC is running - not touching game memory.")
    else:
        r = DeathReader()
        print("attached:", r.try_attach(), "deaths:", r.read())

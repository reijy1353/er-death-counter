import struct

import pytest

from er_counter.boss_memory import BossReader
from er_counter.fights import Snapshot

BASE = 0x140000000
SIZE = 0x4000
HEAP = 0x200000000


class FakeMemory:
    def __init__(self):
        self.parts = {BASE: bytearray(SIZE), HEAP: bytearray(0x10000)}

    def _at(self, address, n):
        for start, data in self.parts.items():
            if start <= address and address + n <= start + len(data):
                return data, address - start
        raise OSError(hex(address))

    def read_bytes(self, address, n):
        data, o = self._at(address, n)
        return bytes(data[o:o + n])

    def read_uint(self, a):
        return struct.unpack("<I", self.read_bytes(a, 4))[0]

    def read_ulonglong(self, a):
        return struct.unpack("<Q", self.read_bytes(a, 8))[0]

    def put(self, address, raw):
        data, o = self._at(address, len(raw))
        data[o:o + len(raw)] = raw

    def u32(self, a, *v):
        self.put(a, struct.pack(f"<{len(v)}I", *v))

    def u64(self, a, v):
        self.put(a, struct.pack("<Q", v))


FE, REPO, FLAGS, GDM = HEAP + 0x100, HEAP + 0x7000, HEAP + 0x7100, HEAP + 0x7200
FIELD = HEAP + 0xB000


@pytest.fixture
def mem():
    m = FakeMemory()
    for i, (name, obj) in enumerate([("CSFeManImp", FE), ("MsgRepositoryImp", REPO),
                                     ("CSFD4VirtualMemoryFlag", FLAGS), ("FieldArea", FIELD)]):
        code, slot = 0x100 + i * 0x20, 0x3000 + i * 8
        m.put(BASE + code, b"\x48\x8b\x0d" + struct.pack("<i", slot - code - 7) + b"\x48\x85\xc9")
        vtable, locator, desc = 0x2008 + i * 0x100, 0x2040 + i * 0x100, 0x2060 + i * 0x100
        m.u64(BASE + slot, obj)
        m.u64(obj, BASE + vtable)
        m.u64(BASE + vtable - 8, BASE + locator)
        m.u32(BASE + locator + 0xC, desc)
        m.put(BASE + desc + 0x10, f".?AV{name}@CS@@".encode() + b"\0")
    for i in range(3):
        m.put(FE + 0x5BF0 + i * 0x20, struct.pack("<i", -1))
    # names: id 900 -> "Margit"
    versions, cats, fmg = HEAP + 0x8000, HEAP + 0x8100, HEAP + 0x8400
    m.u64(REPO + 8, versions), m.u64(versions, cats), m.u64(cats + 8 * 18, fmg)
    m.u32(fmg + 0xC, 1), m.u64(fmg + 0x18, 0x100)
    m.put(fmg + 0x28, struct.pack("<iii", 0, 900, 901))
    m.u64(fmg + 0x100, 0x200), m.put(fmg + 0x200, "Margit".encode("utf-16-le"))
    # places: number 6101100 -> "Bridge of Sacrifice"
    m.u64(cats + 8 * 19, HEAP + 0xA000)
    m.u32(HEAP + 0xA000 + 0xC, 1), m.u64(HEAP + 0xA000 + 0x18, 0x100)
    m.put(HEAP + 0xA000 + 0x28, struct.pack("<iii", 0, 6101100, 6101100))
    m.u64(HEAP + 0xA100, 0x200), m.put(HEAP + 0xA200, "Bridge of Sacrifice".encode("utf-16-le"))
    # flags: one tree node for group 31030
    head, node, blocks = HEAP + 0x9000, HEAP + 0x9100, HEAP + 0x9200
    m.u32(FLAGS + 0x1C, 1000, 125), m.u64(FLAGS + 0x28, blocks), m.u64(FLAGS + 0x38, head)
    m.put(head + 0x19, b"\1"), m.u64(head + 8, node)
    m.u64(node, head), m.u64(node + 0x10, head)
    m.u32(node + 0x20, 31030), m.u32(node + 0x28, 1), m.u32(node + 0x30, 2)
    m.put(blocks + 250 + 100, b"\x80")  # flag 31030800
    return m


@pytest.fixture
def reader(mem):
    r = BossReader(mem, BASE, SIZE)
    assert r.locate()
    return r


def test_not_ready_until_the_objects_exist(mem):
    mem.u64(BASE + 0x3000, 0)
    r = BossReader(mem, BASE, SIZE)
    assert not r.locate()
    mem.u64(BASE + 0x3000, FE)
    assert r.locate()


def test_no_fight(reader):
    assert reader.snapshot(GDM, None) == Snapshot(False)


def test_fight(mem, reader):
    mem.put(GDM + 0xC0, b"\1"), mem.u32(GDM + 0xC8, 31030800), mem.u32(FE + 0x5BF0, 900)
    snap = reader.snapshot(GDM, None)
    assert (snap.fight, snap.entity, snap.bars, snap.group) == (True, 31030800, (900,), 31030)
    assert snap.flags[100] == 0x80 and len(snap.flags) == 125
    mem.u32(GDM + 0xC8, 0)  # boss gone: still reads the block it's told to
    assert reader.snapshot(GDM, 31030).flags == snap.flags
    assert reader.snapshot(GDM, 999).flags is None


def test_names(reader):
    assert reader.name(900) == "Margit"
    assert reader.name(901) is None  # no text
    assert reader.name(5) is None  # not in the list


def test_place(mem, reader):
    assert reader.place() is None  # 0 = nowhere
    mem.u32(FIELD + 0xE4, 6101100)
    assert reader.place() == "Bridge of Sacrifice"
    mem.put(FIELD + 0xE4, struct.pack("<i", -61000))
    assert reader.place() is None


def test_bosses_work_without_the_place(mem):
    mem.u64(BASE + 0x3018, 0)
    r = BossReader(mem, BASE, SIZE)
    assert r.locate() and r.place() is None
    mem.u64(BASE + 0x3018, FIELD), mem.u32(FIELD + 0xE4, 6101100)
    assert r.place() == "Bridge of Sacrifice"  # showed up later
